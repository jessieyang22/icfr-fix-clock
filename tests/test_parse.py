from icfr import parse

TOC = "Item 9A. Controls and Procedures 85 Item 9B. Other Information 86 "
XREF = 'risk factors. See Item 9A, "Controls and Procedures" for details. ' + "filler " * 50
BODY = ("Item 9A. Controls and Procedures Evaluation of Disclosure Controls and Procedures. "
        "Our CEO and CFO concluded that our disclosure controls and procedures were not effective. "
        "Management's Report on Internal Control over Financial Reporting. "
        "Based on this assessment, management concluded that our internal control over financial "
        "reporting was not effective as of December 31, 2024 due to a material weakness related to "
        "user access and program change management in information technology general controls. "
        + "More detail. " * 40)
TEXT = TOC + XREF + BODY + "Item 9B. Other Information None."


def test_item9a_skips_toc_and_xref():
    seg = parse.item9a(TEXT)
    assert seg.startswith("Item 9A. Controls and Procedures Evaluation")
    assert "Item 9B" not in seg


def test_status_mw_and_tags():
    seg = parse.item9a(TEXT)
    assert parse.status(seg) == "mw"
    assert "itgc" in parse.tags(seg)


def test_status_remediated_is_clean():
    seg = ("Management's Report on Internal Control over Financial Reporting. Management concluded that "
           "our internal control over financial reporting was effective as of December 31, 2025. "
           "As of December 31, 2024 our internal control over financial reporting was not effective due to "
           "a material weakness, which has been remediated.")
    assert parse.status(seg) == "clean"
    assert parse.remediation_claimed(seg)


def test_hypothetical_is_not_mw():
    seg = ("If we fail to maintain effective controls, our internal control over financial reporting "
           "could be not effective. Management concluded that our internal control over financial "
           "reporting was effective.")
    assert parse.status(seg) == "clean"


def test_exists_fallback():
    seg = "Management has determined that material weaknesses exist due to limited accounting personnel."
    assert parse.status(seg) == "mw"
    assert "staffing" in parse.tags(seg)


def test_empty_is_none():
    assert parse.status("") == "none"
