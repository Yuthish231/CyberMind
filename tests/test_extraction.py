"""Regression tests: IOC extraction, text cleaning, chunking, query expansion."""

import pytest

from backend.extraction import ioc_extractor
from backend.extraction.ioc_extractor import IOCExtractor
from backend.ingestion.chunker import SemanticChunker
from backend.ingestion.metadata_extractor import extract_metadata
from backend.ingestion.processor import DocumentError, DocumentProcessor
from backend.rag.query_expansion import expand_query
from tests.conftest import APT44, PDFS


@pytest.fixture(autouse=True)
def _no_spacy(monkeypatch):
    monkeypatch.setattr(ioc_extractor, "_load_spacy", lambda: None)


def extract(text):
    return IOCExtractor().extract(text)


# ── CVSS: 10.0 was reported as 0.0 ────────────────────────────────────────────
@pytest.mark.parametrize(
    ("text", "score"),
    [
        ("CVE-2021-44228 has CVSS 10.0 severity", "10.0"),
        ("CVSS 10", "10"),
        ("rated CVSS v3.1: 9.8 critical", "9.8"),
        ("with a CVSS score of 7.5 today", "7.5"),
        ("CVSSv3 base score 8.8", "8.8"),
        ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H 9.8", "9.8"),
        ("CVSS 9.8/10", "9.8"),
        ("CVSS (9.8)", "9.8"),
        ("CVSS v3 is a standard", None),
    ],
)
def test_cvss(text, score):
    assert extract(text).get("CVSS Score") == ([score] if score else None)


# ── Indicators ────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("text", "kind", "expected"),
    [
        ("C2 at 185.220.101[.]5 seen", "IP Address", ["185.220.101.5"]),
        ("C2 at 185(.)220(.)101(.)5 seen", "IP Address", ["185.220.101.5"]),
        ("resolves evil-c2[.]com now", "Domain", ["evil-c2.com"]),
        ("evil[dot]ru", "Domain", ["evil.ru"]),
        ("get hxxps://bad[.]ru/x.php?a=1.", "URL", ["https://bad.ru/x.php?a=1"]),
        ("get hxxp[:]//bad[.]ru/x", "URL", ["http://bad.ru/x"]),
        ("(see http://evil.com/a_(b)).", "URL", ["http://evil.com/a_(b)"]),
        ("mail a[at]b[.]com", "Email", ["a@b.com"]),
        ("version 1.2.3.4.5 here", "IP Address", None),
        ("host 999.1.1.1", "IP Address", None),
        ("2001:db8::1 at 10:15:30", "IPv6 Address", ["2001:db8::1"]),
        ("std::vector and ::", "IPv6 Address", None),
        ("cve-2021-1234 and CVE-2021-1234", "CVE ID", ["CVE-2021-1234"]),
        (r"via HKLM\Software\Run\x, ok", "Registry Key", [r"HKLM\Software\Run\x"]),
        (
            r"dropped C:\Program Files\T\evil.exe and then the actor ran D:\b.exe",
            "File Path (Windows)",
            [r"C:\Program Files\T\evil.exe", r"D:\b.exe"],
        ),
        ("read and /or write to /etc/passwd, 5/6", "File Path (Unix)", ["/etc/passwd"]),
        ("use sigma rules to detect", "Sigma Rule", None),
        ("13ae6f8b9c1d2e3f4a5b6c7d8e9f1a2b", "Bitcoin Address", None),
        ("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa", "Bitcoin Address", "same"),
    ],
)
def test_indicators(text, kind, expected):
    assert extract(text).get(kind) == ([text] if expected == "same" else expected)


# ── Actors and malware ────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("text", "actors"),
    [
        ("Users play a key role; royal mail, akira toriyama", None),
        ("The Play ransomware gang hit", ["Play"]),
        ("The Lapsus$ group attacked", ["Lapsus$"]),
        ("APT44, UNC3886, FIN7, TA505 and apt", ["APT44", "FIN7", "TA505", "UNC3886"]),
        ("lazarus, Lazarus\nGroup, LAZARUS GROUP", ["Lazarus Group"]),
        ("Threat Actor: APT-X\n", ["APT-X"]),
        ("Threat Actor NightVenom\nMalware MedLock Ransomware\n", ["NightVenom"]),
        ("Threat Actor Overview\nThe threat actor group", None),
        ("tactic TA0001", None),
    ],
)
def test_threat_actors(text, actors):
    assert extract(text).get("Threat Actor") == actors


@pytest.mark.parametrize(
    ("text", "malware"),
    [
        ("a beacon in the havoc of raccoon aurora", None),
        ("emotet, EMOTET and Emotet", ["Emotet"]),
        ("deployed ViperRAT then BlackGuard Ransomware v4.2", ["BlackGuard", "ViperRAT"]),
        ("Threat Actor SilentJackal\nMalware CredStealX\n", ["CredStealX"]),
        ("disk encrypted with BitLocker", None),
        ("LockBit ransomware", None),  # a known actor, not a malware family
    ],
)
def test_malware(text, malware):
    assert extract(text).get("Malware") == malware


def test_bundled_reports_yield_their_key_indicators():
    """The app found no actor, malware or domain in most of its own samples."""
    expected = {
        APT44: ("APT44", "ViperRAT", "c2-stealth-command.net"),
        "CyberMind_Sample_Threat_Report.pdf": ("APT-X", "DarkLoader", "secure-update-login.com"),
        "CyberMind_Simulated_TI_Report.pdf": (
            "APT-ShadowFox",
            "ShadowCrypt",
            "secure-invoice-check.com",
        ),
        "Threat_Report_Phishing_Campaign.pdf": (
            "SilentJackal",
            "CredStealX",
            "employee-payroll-check.com",
        ),
        "Threat_Report_Ransomware_Hospital.pdf": (
            "NightVenom",
            "MedLock",
            "support-med-update.net",
        ),
    }
    for name, (actor, malware, domain) in expected.items():
        iocs = extract(DocumentProcessor().process_file((PDFS / name).read_bytes(), name))
        assert actor in iocs["Threat Actor"], name
        assert malware in iocs["Malware"], name
        assert domain in iocs["Domain"], name


def test_metadata_uses_the_same_detection():
    meta = extract_metadata("APT44 used ViperRAT for lateral\nmovement; its executions differ")
    assert meta["threat_actors"] == ["APT44"]
    assert meta["malware_families"] == ["ViperRAT"]
    assert meta["attack_tactics"] == ["TA0008"]


# ── Text cleaning ─────────────────────────────────────────────────────────────
def clean(text, name="a.txt"):
    data = text if isinstance(text, bytes) else text.encode()
    return DocumentProcessor().process_file(data, name)


def test_sentences_about_confidential_data_are_kept():
    text = clean("Attackers stole confidential data and sent it to 45.77.1.9.\nPage 3\nEnd line")
    assert "45.77.1.9" in text
    assert "Page 3" not in text


def test_page_furniture_is_removed_but_not_the_line():
    text = clean("TLP:AMBER | CONFIDENTIAL | INCIDENT\nUnit report Page 1 of 2\n© 2025 Acme\nIOC x")
    assert text == "INCIDENT\nUnit report\nIOC x"


def test_unicode_survives():
    assert "CVE-2021-40444" in clean("Exploits CVE\u20112021\u201140444")
    assert "Café" in clean("In the Café today")
    assert "Группа" in clean("Группа атаковала")


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "cp1252"])
def test_text_encodings(encoding):
    assert clean("APT28 used “1.2.3.4” é".encode(encoding)) == 'APT28 used "1.2.3.4" é'


@pytest.mark.parametrize(
    ("data", "name", "message"),
    [
        (b"", "a.txt", "No readable text"),
        (b"  \n\t", "a.md", "No readable text"),
        (b"not a pdf", "a.pdf", "damaged"),
        (b"%PDF-1.4 truncated", "a.pdf", "damaged|No readable"),
        (b"MZ", "a.exe", "Unsupported"),
        (b"x", "noext", "Unsupported"),
    ],
)
def test_unusable_files_give_a_readable_error(data, name, message):
    with pytest.raises(DocumentError, match=message):
        clean(data, name)


# ── Chunking ──────────────────────────────────────────────────────────────────
def test_chunks_never_exceed_the_limit_and_lose_nothing():
    texts = [
        "ioc " * 5000,  # no punctuation at all: used to become one 20k chunk
        "x" * 4000,  # no spaces either
        "y" * 1600 + ". " + " ".join(f"Short sentence number {i}." for i in range(40)),
        "\n".join(f"10.0.0.{i} C2 server" for i in range(255)),
    ]
    for text in texts:
        chunks = SemanticChunker(1500, 200).chunk_text(text, "a")
        assert all(len(c.text) <= 1500 for c in chunks)
        joined = " ".join(c.text for c in chunks)
        assert set(text.split()) <= set(joined.split()) or "".join(text.split()) in "".join(
            joined.split()
        )
        assert [c.chunk_id for c in chunks] == list(range(len(chunks)))


def test_overlap_repeats_whole_sentences_without_duplicate_chunks():
    text = " ".join(f"Sentence number {i} is here." for i in range(30))
    chunks = [c.text for c in SemanticChunker(200, 60).chunk_text(text, "a")]
    for previous, following in zip(chunks, chunks[1:], strict=False):
        assert previous.rsplit("Sentence", 1)[1] in following
    assert chunks[-1] not in chunks[-2]


def test_bad_chunk_settings_are_rejected():
    with pytest.raises(ValueError, match="chunk_overlap"):
        SemanticChunker(chunk_size=100, chunk_overlap=100)


# ── Query expansion ───────────────────────────────────────────────────────────
def test_ips_is_not_intrusion_prevention():
    assert expand_query("Which IPs were used?") == "Which IPs were used?"
    assert expand_query("a rat in the soc") == "a rat in the soc"
    assert "Remote Access Trojan" in expand_query("Which RAT was used?")


def test_expansion_leaves_identifiers_alone():
    assert expand_query("Explain CVE-2021-40444") == "Explain CVE-2021-40444"
    assert expand_query("list the IOCs") == "list the IOCs (Indicator of Compromise)"
