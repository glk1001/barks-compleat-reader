# cspell:ignore mergetype
import heapq
import json
import os
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import Any, cast

from loguru import logger
from pyuca import Collator
from whoosh.analysis import STOP_WORDS, LowercaseFilter, StopFilter
from whoosh.fields import ID, KEYWORD, TEXT, Schema
from whoosh.index import TOC, FileIndex, clean_files, create_in, exists_in, open_dir
from whoosh.qparser import QueryParser
from whoosh.query import And, Or, Query, Term
from whoosh.reading import IndexReader
from whoosh.searching import Hit, Searcher
from whoosh.writing import CLEAR, IndexWriter

from .alpha_split import first_letter_key, split_alpha_terms
from .barks_titles import ENUM_TO_STR_TITLE
from .comic_book import get_page_str
from .comic_book_info import get_located_one_pagers, get_one_pager_fanta_vol_and_page
from .comics_database import ComicsDatabase
from .entity_types import EntityType
from .search_ports import CorpusTextTotals
from .search_query import AnyTerm, Near, Phrase, SearchLeaf

# The result types moved to search_results; imported here, they stay importable from
# this module too (../barks-ocr's pipeline/whoosh_index.py imports TitleDict from it).
from .search_results import PageInfo, SpeechInfo, TitleDict, TitleInfo, speech_sort_key
from .speech_groupers import PRELIM_ENGINES, OcrTypes, SpeechGroups
from .speech_markup import strip_markup
from .whoosh_barks_terms import (
    ALL_CAPS,
    BARKSIAN_ENTITY_TYPE_MAP,
    BARKSIAN_EXTRA_TERMS,
    CAPITALIZATION_MAP,
    CONTEXT_SENSITIVE_WORDS,
    FRAGMENTS_TO_SUPPRESS,
    MULTI_WORD_TERMS_TO_SUPPRESS,
    TERMS_TO_CAPITALIZE,
    TERMS_TO_REMOVE,
)
from .whoosh_punct_tokenizer import WordWithPunctTokenizer

COLLATOR = Collator()

# Whoosh truncates at this many hits. A common word legitimately appears on more pages
# than this, so the cap is set above the largest realistic result set rather than at a
# round number that would silently drop matches.
_SEARCH_RESULT_LIMIT = 100_000
# The searches are scored, though every result is re-sorted by title, page and group, so
# the scores only decide which hits a search over the limit would keep. With the limit
# above any real result, searching with `scored=False` should find the same for less
# work: an untried saving, to measure before taking.

MY_STOP_WORDS = STOP_WORDS.union(["oh"])

ENTITY_TYPES = list(EntityType)
ENTITY_FIELDS = [f"entities_{t}" for t in ENTITY_TYPES]

# Lowercase→proper-case lookup from curated names for normalizing entity casing
_CURATED_NAME_LOOKUP: dict[str, str] = {t.lower(): t for t in BARKSIAN_EXTRA_TERMS}


def _build_curated_entity_sets() -> dict[EntityType, set[str]]:
    """Build a mapping from EntityType to the set of lowercase curated names for that type."""
    curated: dict[EntityType, set[str]] = {t: set() for t in EntityType}

    for term_set, entity_type in BARKSIAN_ENTITY_TYPE_MAP.items():
        for term in term_set:
            curated[entity_type].add(term.lower())

    # Include context-sensitive canonicals so they survive the curated filter.
    # The entity tagger already returns correct casing for these, so no lookup update needed.
    for fallback_type, fallback_canonical, rules in CONTEXT_SENSITIVE_WORDS.values():
        curated[fallback_type].add(fallback_canonical.lower())
        for _pat, etype, canon in rules:
            curated[etype].add(canon.lower())

    return curated


def _filter_entities_to_curated(
    entities: dict[EntityType, set[str]], curated_sets: dict[EntityType, set[str]]
) -> dict[EntityType, set[str]]:
    """Keep only curated entity names, normalized to their canonical casing."""
    filtered: dict[EntityType, set[str]] = {}
    for entity_type in ENTITY_TYPES:
        curated = curated_sets.get(EntityType(entity_type), set())
        names = entities.get(entity_type, set())
        filtered[entity_type] = {
            _CURATED_NAME_LOOKUP.get(n.lower(), n) for n in names if n.lower() in curated
        }
    return filtered


def _normalize_entity_names(extra_terms: set[str], existing_lower: set[str]) -> set[str]:
    """Normalize entity names against curated sets, filtering garbage spaCy names."""
    normalized = set()
    for t in sorted(extra_terms):  # in one order every build, whatever the set's
        low = t.lower()
        # Skip if a single-word term already covers this
        if low in existing_lower:
            continue
        # Use curated casing if available
        if low in _CURATED_NAME_LOOKUP:
            normalized.add(_CURATED_NAME_LOOKUP[low])
            continue
        # For spaCy-only entities: reject garbage
        if _is_valid_entity_term(t):
            normalized.add(t)
    return normalized


def _starts_like_a_term(term: str) -> bool:
    """Return whether `term` starts with a letter (a-z), a digit or an apostrophe."""
    if not term:
        return False
    first = term[0].lower()
    return ("a" <= first <= "z") or ("0" <= first <= "9") or first == "'"


def _read_sidecar(path: Path) -> Any:  # noqa: ANN401
    """Return a sidecar file's JSON; a missing one says the index needs rebuilding."""
    if not path.exists():
        msg = f"Index sidecar file is missing: {path}. The search index needs rebuilding."
        raise FileNotFoundError(msg)
    return json.loads(path.read_text())


def _is_valid_entity_term(term: str) -> bool:
    """Filter garbage spaCy-only entity names not matched by curated sets."""
    if "\n" in term or not _starts_like_a_term(term):
        return False
    # Reject if any word is all-caps (longer than 2 chars) — speech bubble artifact
    max_caps_len = 2
    return not any(w == w.upper() and len(w) > max_caps_len for w in term.split())


class StaleEntitiesError(ValueError):
    """An entity sidecar names something the bubble it tags does not say."""


def entity_names_absent_from_text(
    entities: dict[EntityType, set[str]], text: str
) -> list[tuple[EntityType, str]]:
    """Return the entity names, with their types, that ``text`` does not contain.

    The tagger copies a name out of the group's own text, or makes one of a word
    of it by ``CAPITALIZATION_MAP`` (the logo's "$CROOGE" is Scrooge), and a hand
    correction can only remove one, so a name the text lacks either way was tagged
    on a different group: the sidecar was made from an earlier grouping of the
    page and the ids have since moved. Case and runs of whitespace (a name across
    a line break) are ignored, as the tagger ignores them. The index build applies
    this to what it is about to write; the reader-files validator applies it to
    the index that was shipped.

    Args:
        entities: The group's curated entities, by type.
        text: The group's plain text (``SpeechText.ai_text``), as the tagger saw it.

    Returns:
        The absent names in entity-type order, each name sorted within its type.

    """
    haystack = " ".join(text.lower().split())
    haystack = " ".join([haystack, *_names_made_of_words(haystack)])
    return [
        (entity_type, name)
        for entity_type in ENTITY_TYPES
        for name in sorted(entities.get(entity_type, set()))
        if " ".join(name.lower().split()) not in haystack
    ]


_WORD_RENAMES = {key.lower(): value.lower() for key, value in CAPITALIZATION_MAP.items()}


def _names_made_of_words(haystack: str) -> list[str]:
    """Return what ``CAPITALIZATION_MAP`` makes of the whole words in ``haystack``.

    The tagger looks its tokens up in the map, and a token ends at punctuation, so
    "$crooge" offers the word "crooge" and the map answers "scrooge".
    """
    return [
        renamed
        for word, renamed in _WORD_RENAMES.items()
        if word in haystack and re.search(rf"(?<![a-z0-9]){re.escape(word)}(?![a-z0-9])", haystack)
    ]


# How many of the things a build was refused for its message names.
_REFUSAL_EXAMPLES_SHOWN = 5


def _first_examples(examples: list[str], separator: str) -> str:
    """Return the first few examples joined, and how many more there are."""
    shown = separator.join(examples[:_REFUSAL_EXAMPLES_SHOWN])
    more = len(examples) - _REFUSAL_EXAMPLES_SHOWN
    return f"{shown} (and {more} more)" if more > 0 else shown


def _stale_entities_message(stale: list[tuple[str, str, str, EntityType, str]]) -> str:
    examples = _first_examples(
        [
            f'"{title}" page {page} group {group} {entity_type} "{name}"'
            for title, page, group, entity_type, name in stale
        ],
        "; ",
    )
    return (
        f"{len(stale)} entity names are not in the text of the bubble they tag, so the"
        " entity sidecars (entities-vol-NN.json) come from an earlier grouping of the"
        " pages. Re-tag the volumes from the current groups, then build again."
        f" Stale: {examples}."
    )


class NoPlaceInWordListError(ValueError):
    """An index build stopped: a word of the text has no place in the word list."""


def terms_with_no_place(terms: Iterable[str]) -> list[str]:
    """Return the terms the word list has no letter for, sorted.

    The list is browsed under A to Z, the digits and the apostrophe
    (``alpha_split.first_letter_key``), so a term starting with anything else, a
    Greek letter in a formula say, cannot be put in it.

    Args:
        terms: The words as the list would show them.

    Returns:
        The terms that would stop the list being split, in order.

    """
    no_place = []
    for term in terms:
        try:
            first_letter_key(term)
        except ValueError:
            no_place.append(term)
    return sorted(no_place)


def _no_place_message(terms: list[str]) -> str:
    examples = _first_examples([f'"{term}"' for term in terms], ", ")
    return (
        f"{len(terms)} words of the text have no place in the word list, which is browsed"
        " under A to Z, the digits and the apostrophe. Add each to TERMS_TO_REMOVE"
        " (whoosh_barks_terms.py) to leave it out of the list, then build again."
        f" Words: {examples}."
    )


# What a sidecar's working file ends with: ".speakers.json.4711.saving".
_SAVING_SUFFIX = ".saving"


def _write_sidecars_whole(contents: dict[Path, Any]) -> None:
    """Write each sidecar beside itself, then swap them all in.

    Opening a file itself for writing empties it first, so a value that cannot be
    written, a full disk or a crash would leave the reader an empty or cut-short list.
    Every file is written before any is swapped in, so a failure while writing leaves
    every sidecar as it was, and not some of them new beside the rest.

    Args:
        contents: Each sidecar's path and the JSON value it is to hold.

    """
    saving = {
        path: path.with_name(f".{path.name}.{os.getpid()}{_SAVING_SUFFIX}") for path in contents
    }
    try:
        for path, value in contents.items():
            with saving[path].open("w") as f:
                json.dump(value, f, indent=4)
        for path, saving_path in saving.items():
            saving_path.replace(path)
    except BaseException:
        for saving_path in saving.values():
            saving_path.unlink(missing_ok=True)
        raise


def _clear_leftover_saving_files(folder: Path) -> None:
    """Delete the working files a killed build left in ``folder``.

    A build that fails deletes its own; one killed outright cannot, and the file
    would be counted with the folder's data and shipped in the next data pack.
    """
    for leftover in folder.glob(f".*{_SAVING_SUFFIX}"):
        logger.warning(f'Deleting the working file an earlier build left: "{leftover}".')
        leftover.unlink(missing_ok=True)


def get_index_one_pagers() -> list[tuple[str, int, str]]:
    """Return the located one-pagers, each with the volume and page its bubbles are on.

    A one-pager is no comic of its own, so it is no story of the index. One that a
    story has as a page is indexed under that story; one that no story has is
    indexed under its own title. Either way its bubbles are on its page.

    Returns:
        ``(title, volume, page)`` triples, the page as the index stores it ("112").

    """
    one_pagers = []
    for title in get_located_one_pagers():
        volume, page = get_one_pager_fanta_vol_and_page(title)
        assert volume is not None
        assert page is not None
        one_pagers.append((ENUM_TO_STR_TITLE[title], volume, get_page_str(page)))
    return one_pagers


def build_index_schema() -> Schema:
    """Return the Whoosh schema for the speech index.

    Shared by the index builder and by tests, so a schema change cannot leave a
    hand-copied duplicate silently passing against the old field set.
    """
    # For keeping apostrophes and hyphens within words
    punct_analyzer = (
        WordWithPunctTokenizer() | LowercaseFilter() | StopFilter(stoplist=MY_STOP_WORDS)
    )
    entity_fields = {
        f"entities_{entity_type}": KEYWORD(stored=True, commas=True, scorable=True)
        for entity_type in ENTITY_TYPES
    }
    return Schema(
        title=ID(stored=True),
        fanta_vol=ID(stored=True),
        fanta_page=ID(stored=True),
        comic_page=ID(stored=True),
        content_id=ID(stored=True),
        panel_num=ID(stored=True),
        # The raw speaker value, so a filter is an exact term match and how it
        # reads on screen stays the reader's business. Empty when no call.
        speaker=ID(stored=True),
        # What kind of lettering the group is, as the prelim file has it (one of
        # `speech_types.GROUP_TYPE_OPTIONS`). No search reads it: the Statistics
        # generators do, to tell a sound effect from a sign. An index built before
        # 2026-12-22 has no such field.
        type=ID(stored=True),
        unstemmed=TEXT(stored=False, lang="en", analyzer=punct_analyzer),
        content_raw=TEXT(stored=True, lang="en"),
        **entity_fields,
    )


def _term_positions(
    reader: IndexReader, terms: tuple[str, ...], doc_numbers: list[int]
) -> dict[int, list[int]]:
    """Return where in each of `doc_numbers` (sorted) any of `terms` stands, from the postings."""
    positions: dict[int, list[int]] = defaultdict(list)
    for term in terms:
        if ("unstemmed", term) not in reader:
            continue
        matcher = reader.postings("unstemmed", term)
        for docnum in doc_numbers:
            if matcher.is_active() and matcher.id() < docnum:
                matcher.skip_to(docnum)
            if not matcher.is_active():
                break
            if matcher.id() == docnum:
                positions[docnum].extend(matcher.value_as("positions"))
    return positions


def _leaf_words(leaf: SearchLeaf) -> tuple[str, ...]:
    """Return the words a leaf searches for, to tell which entity types a hit names."""
    match leaf:
        case AnyTerm(terms):
            return terms
        case Phrase(words):
            return words
        case Near(left, right, _):
            return left.terms + right.terms


class SearchEngine:
    def __init__(self, index_dir: Path) -> None:
        self._index = open_dir(index_dir)
        # Each story's documents (bubbles), read once: the index does not change while open.
        self._title_docs: dict[str, frozenset[int]] = {}

        self._unstemmed_terms_path = self._index.storage.folder / "unstemmed-terms.json"
        self._cleaned_terms_path = self._index.storage.folder / "cleaned-unstemmed-terms.json"
        self._cleaned_alpha_split_terms_path = (
            self._index.storage.folder / "cleaned-alpha-split-unstemmed-terms.json"
        )
        self._most_common_unstemmed_terms_path = (
            self._index.storage.folder / "most-common-unstemmed-terms.json"
        )
        self._least_common_unstemmed_terms_path = (
            self._index.storage.folder / "least-common-unstemmed-terms.json"
        )
        self._entity_terms_paths = {
            t: self._index.storage.folder / f"entities-{t}-terms.json" for t in ENTITY_TYPES
        }
        self._speakers_path = self._index.storage.folder / "speakers.json"

    @staticmethod
    def _get_entity_types(hit: Hit, search_words: str) -> tuple[str, ...]:
        # Match whole words, not substrings: a substring test makes short query tokens
        # ("or", "a") match unrelated entity names.
        # Stop words are never searched, so a name is not matched by its "the" or "of".
        words_lower = {w.lower() for w in search_words.split()} - STOP_WORDS
        types = []
        for entity_type in ENTITY_TYPES:
            field_value = hit.get(f"entities_{entity_type}", "")
            if field_value:
                name_words = {
                    word for name in field_value.split(",") for word in name.strip().lower().split()
                }
                if words_lower & name_words:
                    types.append(entity_type)
        return tuple(types)

    def _collect_and_sort_results(self, hits: list[Hit], search_words: str) -> TitleDict:
        prelim_results = defaultdict(TitleInfo)
        for hit in hits:
            comic_title = hit["title"]
            prelim_results[comic_title].fanta_vol = int(hit["fanta_vol"])

            fanta_page = hit["fanta_page"]
            comic_page = hit["comic_page"]
            # The stored `content_raw` carries markup; what was indexed did not.
            stored_text = hit["content_raw"]
            speech_info = SpeechInfo(
                group_id=hit["content_id"],
                panel_num=int(hit["panel_num"]),
                speech_text=strip_markup(stored_text),
                speech_text_markup=stored_text,
                entity_types=self._get_entity_types(hit, search_words),
                # `.get`: an index built before the speaker field existed still
                # loads, and simply shows unlabelled bubbles.
                speaker=hit.get("speaker") or None,
            )

            if fanta_page not in prelim_results[comic_title].fanta_pages:
                prelim_results[comic_title].fanta_pages[fanta_page] = PageInfo(
                    comic_page, [speech_info]
                )
            else:
                existing_page = prelim_results[comic_title].fanta_pages[fanta_page]
                if existing_page.comic_page != comic_page:
                    msg = (
                        f'Index inconsistency for "{comic_title}": fanta page {fanta_page}'
                        f" maps to both comic page {existing_page.comic_page} and {comic_page}."
                    )
                    raise ValueError(msg)
                existing_page.speech_info_list.append(speech_info)

        title_results: TitleDict = {}
        for title in sorted(prelim_results.keys()):
            title_info = TitleInfo(fanta_vol=prelim_results[title].fanta_vol)
            for fanta_page in sorted(prelim_results[title].fanta_pages.keys()):
                page_info = prelim_results[title].fanta_pages[fanta_page]
                page_info.speech_info_list.sort(key=speech_sort_key)
                title_info.fanta_pages[fanta_page] = page_info
            title_results[title] = title_info

        return title_results

    def _parse_literal(self, field_name: str, text: str) -> Query:
        """Parse ``text`` as a literal phrase rather than a query expression.

        Every caller passes a term taken from the index or a name chosen from a list,
        never hand-written Whoosh syntax. Quoting keeps characters that the parser
        would otherwise treat as operators -- the index holds terms like
        ``500,000,000...`` -- from being reinterpreted or raising.
        """
        escaped = text.replace("\\", "\\\\").replace('"', '\\"')
        return QueryParser(field_name, self._index.schema).parse(f'"{escaped}"')

    def find_words(self, search_words: str, speaker: str | None = None) -> TitleDict:
        """Full-text search over the speech, optionally only what one speaker said.

        Args:
            search_words: The phrase to find.
            speaker: A stored speaker value (``"Scrooge"``, ``"other:Witch
                Hazel"``) to restrict the hits to, or None for everyone.

        Returns:
            Matching titles with page and speech-bubble detail.

        """
        with self._index.searcher() as searcher:
            query = self._parse_literal("unstemmed", search_words)
            query = self._said_by(query, speaker)
            results = searcher.search(query, limit=_SEARCH_RESULT_LIMIT)
            return self._collect_and_sort_results(results, search_words)

    def _said_by(self, query: Query, speaker: str | None) -> Query:
        """Return `query` narrowed to one speaker's bubbles; as it was for no speaker."""
        if not speaker:
            return query
        if "speaker" in self._index.schema:
            return And([query, Term("speaker", speaker)])
        # Built before the field existed. Filtering is optional UI, so answer the
        # unfiltered question rather than fail it.
        logger.warning(
            "Search index has no speaker field; ignoring speaker filter."
            " The search index needs rebuilding."
        )
        return query

    def find_bubbles(
        self,
        leaf: SearchLeaf,
        speaker: str | None = None,
        titles: frozenset[str] | None = None,
    ) -> TitleDict:
        """Return the bubbles one leaf of a typed word query matches.

        Any of a word's terms (its forms, a wildcard's words); a phrase, its words
        next to each other in order; or a NEAR pair, a term from each side at most
        ``distance`` words apart in either order (stop words not counted, as the
        index drops them). All in the unstemmed field, one bubble at a time.

        Args:
            leaf: What to find.
            speaker: A stored speaker value to restrict the hits to, or None.
            titles: The stories to search, or None for all; empty finds nothing.

        Returns:
            Matching titles with page and speech-bubble detail.

        """
        if titles is not None and not titles:
            return {}
        with self._index.searcher() as searcher:
            query = self._leaf_query(leaf)
            query = self._said_by(query, speaker)
            title_filter = None if titles is None else self._docs_of_titles(searcher, titles)
            hits = list(searcher.search(query, limit=_SEARCH_RESULT_LIMIT, filter=title_filter))
            if isinstance(leaf, Near):
                hits = self._near_hits(searcher, hits, leaf)
            return self._collect_and_sort_results(hits, " ".join(_leaf_words(leaf)))

    @staticmethod
    def _near_hits(searcher: Searcher, hits: list[Hit], near: Near) -> list[Hit]:
        """Keep the bubbles with a term from each side at most ``distance`` words apart.

        Checked here from the index's positions rather than with Whoosh's SpanNear2,
        which goes wrong when a term is on both sides (``duck NEAR ducks``: each side
        holds duck's forms). Against the shipped index, quack NEAR quack found 5
        bubbles and (quack OR quacking) NEAR quack none.
        """
        doc_numbers = sorted({hit.docnum for hit in hits})
        reader = searcher.reader()
        lefts = _term_positions(reader, near.left.terms, doc_numbers)
        rights = _term_positions(reader, near.right.terms, doc_numbers)
        near_docs = {d for d in doc_numbers if near.is_near(lefts.get(d, []), rights.get(d, []))}
        return [hit for hit in hits if hit.docnum in near_docs]

    def _docs_of_titles(self, searcher: Searcher, titles: frozenset[str]) -> set[int]:
        """Return the documents (bubbles) of the stories `titles`: a search's filter, as a set.

        Whoosh turns an OR of title terms into one by walking it document by document,
        which took a second for a hundred and more stories ("duck money": the stories
        "duck" was found in). Read from each title's own postings, and kept, it takes
        a few milliseconds, then none.
        """
        reader = searcher.reader()
        docs: set[int] = set()
        for title in titles:
            if title not in self._title_docs:
                known = ("title", title) in reader
                ids = reader.postings("title", title).all_ids() if known else ()
                self._title_docs[title] = frozenset(ids)
            docs |= self._title_docs[title]
        return docs

    def _leaf_query(self, leaf: SearchLeaf) -> Query:
        match leaf:
            case AnyTerm(terms):
                return Or([Term("unstemmed", t) for t in terms])
            case Phrase(words):
                return self._parse_literal("unstemmed", " ".join(words))
            case Near(left, right, _):  # the bubbles with both; _near_hits checks the distance
                return And(
                    [
                        Or([Term("unstemmed", t) for t in left.terms]),
                        Or([Term("unstemmed", t) for t in right.terms]),
                    ]
                )

    def get_speakers(self) -> dict[str, int]:
        """Return every stored speaker value with its group count, most frequent first.

        Read from the ``speakers.json`` sidecar. Unlike the term sidecars, a
        missing file is not an error: an index built before speakers existed is
        still a working index, just one without a speaker filter.

        Returns:
            ``{speaker_value: group_count}`` in descending count order, or an
            empty dict when the sidecar is absent.

        """
        if not self._speakers_path.exists():
            return {}
        return json.loads(self._speakers_path.read_text())

    def _get_speaker_counts(self) -> dict[str, int]:
        """Count groups per stored speaker value, most frequent first."""
        counts: Counter[str] = Counter()
        for fields in self.iter_all_stored_fields():
            speaker = fields.get("speaker")
            if speaker:
                counts[speaker] += 1
        return dict(counts.most_common())

    def iter_all_stored_fields(self) -> Iterator[dict[str, str]]:
        """Yield stored fields for every document in the index."""
        with self._index.reader() as reader:
            for docnum in reader.all_doc_ids():
                yield reader.stored_fields(docnum)

    def get_all_titles(self) -> set[str]:
        """Return every story the index holds a bubble of."""
        with self._index.reader() as reader:
            return {t.decode("utf-8") for t in reader.lexicon("title")}

    def get_corpus_text_totals(self) -> CorpusTextTotals:
        """Aggregate corpus-wide totals in one pass over the whole index."""
        num_text_entities = 0
        num_words = 0
        titles: set[str] = set()
        pages: set[tuple[str, str]] = set()
        panels: set[tuple[str, str, str]] = set()

        for fields in self.iter_all_stored_fields():
            num_text_entities += 1
            # The stored `content_raw` carries markup, so strip it before counting:
            # "[b] SABOTEURS [/b]" is one word of lettering, not three.
            num_words += len(strip_markup(fields["content_raw"]).split())
            titles.add(fields["title"])
            pages.add((fields["fanta_vol"], fields["fanta_page"]))
            panels.add((fields["fanta_vol"], fields["fanta_page"], fields["panel_num"]))

        # A one-pager a story has as a page is indexed under the story: its text is
        # in the index as much as that of one indexed under its own title.
        titles.update(
            title_str
            for title_str, volume, page in get_index_one_pagers()
            if (str(volume), page) in pages
        )

        return CorpusTextTotals(
            num_text_entities=num_text_entities,
            num_words=num_words,
            num_titles=len(titles),
            num_pages=len(pages),
            num_panels=len(panels),
        )

    def get_cleaned_terms(self) -> list[str]:
        """Return the index's words as displayed; a missing sidecar raises FileNotFoundError."""
        return _read_sidecar(self._cleaned_terms_path)

    def get_cleaned_alpha_split_terms(self) -> dict[str, dict[str, list[str]]]:
        """Return the displayed words split by first letters; a missing sidecar raises."""
        return _read_sidecar(self._cleaned_alpha_split_terms_path)

    def find_entities(self, entity_type: str, entity_name: str) -> TitleDict:
        """Return the bubbles tagged with one entity name.

        Args:
            entity_type: The entity's type (``person``, ``location``, ...).
            entity_name: The name, whole.

        Returns:
            Matching titles with page and speech-bubble detail.

        """
        # The name is quoted so multi-word names (e.g. "Duk Duk") match as a single
        # token in the comma-separated KEYWORD field.
        with self._index.searcher() as searcher:
            query = self._parse_literal(f"entities_{entity_type}", entity_name)
            results = searcher.search(query, limit=_SEARCH_RESULT_LIMIT)
            return self._collect_and_sort_results(results, entity_name)

    def get_entity_terms(self, entity_type: str) -> list[str]:
        """Return the names of one entity type the index holds; none if it was built untagged."""
        path = self._entity_terms_paths[EntityType(entity_type)]
        if path.exists():
            return json.loads(path.read_text())
        return []

    def get_alpha_split_entity_terms(self, entity_type: str) -> dict[str, dict[str, list[str]]]:
        """Return one entity type's names split by first letters, leaving out garbage names."""
        terms = self.get_entity_terms(entity_type)
        if not terms:
            return {}
        # Entity terms may contain garbage entries with invalid first chars (e.g. "-ER-").
        # Filter to only terms starting with a letter, digit, or apostrophe.
        valid = [t for t in terms if _starts_like_a_term(t)]
        return split_alpha_terms(valid) if valid else {}


def _cancel_build(index: FileIndex, writer: IndexWriter) -> None:
    """Cancel a build's writer and delete the files it left, so the old index stays whole.

    A cancelled writer closes its new segment's files but leaves them in the folder;
    Whoosh would delete them only at the next commit. Deleting every file no table
    of contents names leaves the folder as the last commit made it.

    Args:
        index: The index being built.
        writer: Its writer, not yet committed.

    """
    writer.cancel()
    toc = TOC.read(index.storage, index.indexname)
    clean_files(index.storage, index.indexname, toc.generation, toc.segments)


class SearchEngineCreator(SearchEngine):
    def __init__(
        self, comics_database: ComicsDatabase, index_dir: Path, ocr_index_to_use: OcrTypes
    ) -> None:
        # An engine whose prelim files are never read has no page to index, and an
        # index built from nothing looks exactly like one that was built.
        if ocr_index_to_use not in PRELIM_ENGINES:
            kept = ", ".join(PRELIM_ENGINES)
            msg = f'No prelim pages are read for "{ocr_index_to_use}": index one of {kept}.'
            raise ValueError(msg)

        self._comics_database = comics_database
        self._ocr_index_to_use = ocr_index_to_use

        index_dir.mkdir(parents=True, exist_ok=True)
        if not exists_in(index_dir):
            create_in(index_dir, build_index_schema())

        # Opens the index; sets up self._index and the sidecar paths.
        super().__init__(index_dir)
        # The old index is kept until a build commits: Whoosh writes the new segment
        # beside the old ones and switches to it with a new table of contents, so a
        # build that fails first leaves the old index in use, and no file in use is
        # ever moved (Windows refuses that). The build takes today's schema, not the
        # one the old index was saved with.
        self._index = open_dir(index_dir, schema=build_index_schema())

    def get_search_engine(self) -> SearchEngine:
        """Return a read-only search engine backed by the index just built."""
        return self

    def index_volumes(
        self,
        volumes: list[int],
        entity_tagger: Callable[[str], dict[str, set[str]]] | None = None,
        entity_provider: Callable[[str, str, str], dict[str, set[str]]] | None = None,
        *,
        skip_missing_pages: bool = False,
    ) -> None:
        """Build the index for ``volumes``, then write every sidecar.

        A build that fails before it commits (a stale entity, a word the word list
        has no place for, a missing page, a crash) leaves the old index and every
        sidecar as they were. One that fails after, working the sidecars out or
        writing them, leaves the new index beside the old sidecars, each of them
        whole. Only a failure while the written files are swapped in, one rename
        after another, can leave some sidecars new and the rest old.

        Args:
            volumes: The Fantagraphics volumes to index.
            entity_tagger: Tags a group's text with entities, when no provider.
            entity_provider: Looks up a group's curated entities by title, page, id.
            skip_missing_pages: When True, a page with no prelim OCR file is
                warned about and left out rather than failing the whole build.
                Off by default: a silent hole is an incomplete search index, so
                a caller has to ask for it, and should say what it skipped.

        """
        _clear_leftover_saving_files(Path(self._index.storage.folder))

        self._index_volume_titles(
            volumes,
            entity_tagger=entity_tagger,
            entity_provider=entity_provider,
            skip_missing_pages=skip_missing_pages,
        )

        # Every sidecar is worked out before any is written, and each is swapped in
        # whole: a list that cannot be made stops here with every file as it was,
        # where it once left the word list's file empty beside a new index.
        _write_sidecars_whole(
            self._sidecar_contents(
                volumes, with_entity_terms=bool(entity_tagger or entity_provider)
            )
        )

    def _sidecar_contents(self, volumes: list[int], *, with_entity_terms: bool) -> dict[Path, Any]:
        """Return what each sidecar file is to hold, read from the index just committed.

        Args:
            volumes: The volumes the index holds.
            with_entity_terms: Whether the build tagged entities, so the entity term
                lists are made again; without, the lists already there are kept.

        Returns:
            Each sidecar's path and its JSON value. Nothing is written.

        """
        contents: dict[Path, Any] = {self._index.storage.folder / "volumes.json": volumes}

        if with_entity_terms:
            entity_terms = self._entity_term_lists()
            contents.update(
                {self._entity_terms_paths[t]: terms for t, terms in entity_terms.items()}
            )
        else:
            entity_terms = {t: self.get_entity_terms(t) for t in ENTITY_TYPES}
        all_entity_names = {name for terms in entity_terms.values() for name in terms}

        with self._index.reader() as reader:
            all_unstemmed_terms = [t.decode("utf-8") for t in reader.lexicon("unstemmed")]
        cleaned_terms = sorted(
            self._get_cleaned_terms(all_unstemmed_terms, entity_names=all_entity_names),
            key=COLLATOR.sort_key,
        )
        contents[self._unstemmed_terms_path] = all_unstemmed_terms
        contents[self._cleaned_terms_path] = cleaned_terms
        contents[self._cleaned_alpha_split_terms_path] = split_alpha_terms(cleaned_terms)
        contents[self._most_common_unstemmed_terms_path] = (
            self._get_ai_text_term_frequencies().most_common()
        )
        contents[self._least_common_unstemmed_terms_path] = self._get_least_common_ai_text_terms()
        contents[self._speakers_path] = self._get_speaker_counts()

        return contents

    def _index_volume_titles(
        self,
        volumes: list[int],
        entity_tagger: Callable[[str], dict[str, set[str]]] | None = None,
        entity_provider: Callable[[str, str, str], dict[str, set[str]]] | None = None,
        *,
        skip_missing_pages: bool = False,
    ) -> None:
        all_speech_groups = SpeechGroups(self._comics_database)
        curated_sets = _build_curated_entity_sets()
        # Every (title, page, group, type, name) whose name the group's text lacks.
        stale: list[tuple[str, str, str, EntityType, str]] = []
        # Every word the index will hold: what its lexicon lists once committed.
        analyzer = self._index.schema["unstemmed"].analyzer
        words: set[str] = set()

        writer = self._index.writer()

        try:
            # The stories, and the one-pagers no story carries: a list of the
            # stories alone leaves those one-pagers' bubbles out of the index.
            for title_str, title in all_speech_groups.get_titles_with_speech(volumes):
                speech_page_groups = all_speech_groups.get_speech_page_groups(
                    title, skip_missing=skip_missing_pages
                )
                for speech_page in speech_page_groups:
                    if speech_page.ocr_index != self._ocr_index_to_use:
                        continue
                    for group_id, speech_text in speech_page.speech_groups.items():
                        if entity_provider:
                            entities = entity_provider(title_str, speech_page.fanta_page, group_id)
                        elif entity_tagger:
                            entities = entity_tagger(speech_text.ai_text)
                        else:
                            entities = None

                        if entities is not None:
                            entities = _filter_entities_to_curated(
                                cast("dict[EntityType, set[str]]", entities), curated_sets
                            )
                            stale.extend(
                                (title_str, speech_page.fanta_page, group_id, entity_type, name)
                                for entity_type, name in entity_names_absent_from_text(
                                    entities, speech_text.ai_text
                                )
                            )
                            entity_kwargs = {
                                f"entities_{et}": ",".join(sorted(entities.get(et, set())))
                                for et in ENTITY_TYPES
                            }
                        else:
                            entity_kwargs = dict.fromkeys(ENTITY_FIELDS, "")

                        words.update(
                            token.text for token in analyzer(speech_text.ai_text, mode="index")
                        )
                        writer.add_document(
                            title=title_str,
                            fanta_vol=str(speech_page.fanta_vol),
                            fanta_page=speech_page.fanta_page,
                            comic_page=speech_page.comic_page,
                            content_id=group_id,
                            panel_num=str(speech_text.panel_num),
                            speaker=speech_text.speaker.speaker if speech_text.speaker else "",
                            type=speech_text.type,
                            unstemmed=speech_text.ai_text,
                            # Indexed stripped, stored marked up. Whoosh's
                            # `_stored_<field>` convention lets one field do both, so
                            # a search for "saboteurs" still matches a group lettered
                            # "[b]SABOTEURS[/b]" while the reader gets the tags back
                            # to render. Indexing the marked-up form instead would
                            # put "b" and split words into the lexicon.
                            content_raw=strip_markup(speech_text.raw_ai_text),
                            _stored_content_raw=speech_text.raw_ai_text,
                            **entity_kwargs,
                        )

            # Asked in here: an interrupt while it is worked out cancels the build too.
            refusal = self._why_not_commit(stale, words)

        except BaseException:
            _cancel_build(self._index, writer)
            raise

        if refusal is not None:
            # Nothing of this build is kept, and the old index stays in use.
            _cancel_build(self._index, writer)
            raise refusal

        # Replaces every old segment with the new one, in one new table of contents.
        writer.commit(mergetype=CLEAR)

    def _why_not_commit(
        self, stale: list[tuple[str, str, str, EntityType, str]], words: set[str]
    ) -> ValueError | None:
        """Return the error a finished walk must stop with, or None when it may commit.

        An index tagging the wrong bubbles is worse than an old one. A word the word
        list has no place for is found here, while the old index and its lists can
        stay: found once the index was committed, the list could not be made for the
        new one. Each message says how to make a build that commits.

        Args:
            stale: Every (title, page, group, type, name) whose name its group's text lacks.
            words: Every word the index would hold.

        """
        if stale:
            return StaleEntitiesError(_stale_entities_message(stale))
        no_place = terms_with_no_place(self._get_cleaned_terms(sorted(words)))
        if no_place:
            return NoPlaceInWordListError(_no_place_message(no_place))
        return None

    def _entity_term_lists(self) -> dict[EntityType, list[str]]:
        """Return each entity type's names in the index, sorted."""
        with self._index.reader() as reader:
            return {
                entity_type: sorted(
                    {t.decode("utf-8") for t in reader.lexicon(f"entities_{entity_type}")}
                )
                for entity_type in ENTITY_TYPES
            }

    def _get_ai_text_term_frequencies(self) -> Counter:
        token_counts = Counter()

        with self._index.reader() as reader:
            # iter_field yields (text, terminfo); weight() is the word's total uses
            # across all bubbles, not the number of bubbles holding it.
            for text, terminfo in reader.iter_field("unstemmed"):
                token_counts[text.decode("utf-8")] = round(terminfo.weight())

        return token_counts

    def _get_least_common_ai_text_terms(self, top_n: int = 200) -> list[tuple[str, int]]:
        with self._index.reader() as reader:
            # (text, total_freq) pairs; the key orders the heap by frequency first,
            # then by text so ties come out in a stable order.
            term_generator = (
                (text.decode("utf-8"), round(terminfo.weight()))
                for text, terminfo in reader.iter_field("unstemmed")
                if terminfo.weight() > 1
            )

            # Efficiently find the N smallest items without sorting the whole list.
            return heapq.nsmallest(
                top_n, term_generator, key=lambda term_count: (term_count[1], term_count[0])
            )

    @staticmethod
    def _get_cleaned_terms(
        unstemmed_terms: list[str],
        entity_names: set[str] | None = None,
    ) -> set[str]:
        cleaned_terms = set()
        for term in unstemmed_terms:
            if term in TERMS_TO_REMOVE:
                continue
            if term in FRAGMENTS_TO_SUPPRESS:
                continue

            if term in CAPITALIZATION_MAP:
                cleaned_term = CAPITALIZATION_MAP[term]
            elif term in ALL_CAPS:
                cleaned_term = term.upper()
            elif term in TERMS_TO_CAPITALIZE:
                cleaned_term = term.capitalize()
            else:
                cleaned_term = term

            if cleaned_term:
                cleaned_terms.add(cleaned_term)

        extra_terms = (
            set(BARKSIAN_EXTRA_TERMS | entity_names) if entity_names else set(BARKSIAN_EXTRA_TERMS)
        )
        existing_lower = {t.lower() for t in cleaned_terms}
        normalized_extra = _normalize_entity_names(extra_terms, existing_lower)
        result = cleaned_terms.union(normalized_extra)
        suppress_lower = {t.lower() for t in MULTI_WORD_TERMS_TO_SUPPRESS}
        return {t for t in result if t.lower() not in suppress_lower}
