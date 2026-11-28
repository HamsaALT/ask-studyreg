from ingest.parse import (
    Line,
    lines_from_pages,
    merge_lone_bullets,
    normalize,
    parse_html,
    remove_running_headers,
)


def test_normalize_fixes_ligatures_and_whitespace():
    assert normalize("  ﬁnal  exam \t") == "final exam"


def test_lines_from_pages_numbers_pages_from_one_and_drops_empty_lines():
    lines = lines_from_pages(["first\n\n  \nsecond", "third"])
    assert lines == [Line("first", 1), Line("second", 1), Line("third", 2)]


def test_remove_running_headers_drops_repeated_lines_and_page_numbers():
    header = "Studieordning for bacheloruddannelsen i software, 2025, København"
    pages = [f"{header}\n{n}\ncontent on page {n}" for n in range(1, 5)]
    lines = remove_running_headers(lines_from_pages(pages))
    assert [line.text for line in lines] == [f"content on page {n}" for n in range(1, 5)]


def test_remove_running_headers_keeps_everything_in_short_documents():
    lines = lines_from_pages(["same", "same"])
    assert len(remove_running_headers(lines)) == 2


def test_merge_lone_bullets():
    lines = [Line("•", 1), Line("afgrænse et problem", 1), Line("plain", 1)]
    assert merge_lone_bullets(lines) == [Line("• afgrænse et problem", 1), Line("plain", 1)]


HTML = """
<html><body>
  <div id="nav"><h2>Menu</h2><p>not part of the curriculum</p></div>
  <div id="study">
    <h1>Studieordning</h1>
    <h2 id="7:_Adgangskrav">7: Adgangskrav</h2>
    <p>Optagelse forudsætter en <em>gymnasial</em> uddannelse.</p>
    <ul><li>Dansk A</li><li>Matematik A</li></ul>
    <h2 id="18:_Uddannelsesoversigt">18: Uddannelsesoversigt</h2>
    <table>
      <tr><td>Modulnavn</td><td>ECTS</td></tr>
      <tr><td>Imperativ programmering (DSNSWCB133)</td><td>5</td></tr>
    </table>
  </div>
</body></html>
"""


def test_parse_html_turns_h2_into_paragraph_headings_with_anchors():
    lines = parse_html(HTML)
    assert lines[0] == Line("§ 7: Adgangskrav", anchor="7:_Adgangskrav")
    assert Line("§ 18: Uddannelsesoversigt", anchor="18:_Uddannelsesoversigt") in lines


def test_parse_html_keeps_inline_text_on_one_line_and_lists_as_bullets():
    texts = [line.text for line in parse_html(HTML)]
    assert "Optagelse forudsætter en gymnasial uddannelse." in texts
    assert "• Dansk A" in texts


def test_parse_html_renders_table_rows_and_tracks_anchor():
    lines = parse_html(HTML)
    row = next(line for line in lines if "DSNSWCB133" in line.text)
    assert row.text == "Imperativ programmering (DSNSWCB133) | 5"
    assert row.anchor == "18:_Uddannelsesoversigt"


def test_parse_html_ignores_content_outside_the_study_container():
    assert all("not part of" not in line.text for line in parse_html(HTML))
