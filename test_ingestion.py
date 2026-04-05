# Test document processor and ingestion
from utils.document_processor import DocumentProcessor
from utils.vector_store import VectorStore

# Create sample threat report text
threat_report = """
THREAT REPORT: APT28 INFRASTRUCTURE ANALYSIS

Executive Summary:
APT28, also known as Fancy Bear, continues to conduct espionage operations targeting NATO members.

IOC Details:

Infrastructure Overview:
- Primary C2: 192.168.100.55
- Backup C2: 10.1.1.50  
- Secondary domain: compromise.ru

Malware Analysis:
We discovered samples of PlugX and Emotet being used in coordinated attacks.
Sample hashes:
- MD5: d41d8cd98f00b204e9800998ecf8427e
- SHA256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855

Exploitation:
CVE-2021-44228 was leveraged to establish initial access.
CVE-2022-21894 was used for privilege escalation.

MITRE ATT&CK Techniques:
- T1087 (Account Discovery)
- T1110 (Brute Force)
- T1566 (Phishing)
- T1566.002 (Phishing: Spearphishing Link)

Email addresses:
- attacker@evil.onion
- cmd@compress.ru

Registry keys modified:
HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Run
HKEY_LOCAL_MACHINE\\System\\CurrentControlSet\\Services\\

Encoded payloads detected at:
C:\\Users\\Public\\Downloads\\update.exe
/var/tmp/.cache/firefox/

IOC Summary:
This report details APT28's continued operations and provides defenders
with comprehensive IOC coverage for detection and hunting.
"""

print("\n" + "="*80)
print("TESTING DOCUMENT PROCESSOR AND INGESTION")
print("="*80)

# Test document processor
dp = DocumentProcessor()
print("\n--- Processing threat report ---")
chunks = dp.process_file(threat_report.encode('utf-8'), "threat_report.txt")

print(f"\n--- Testing Vector Store Ingestion ---")
vs = VectorStore()
total_chunks, duplicate = vs.add_chunks(chunks)
print(f"\nVector store now contains {total_chunks} chunks (duplicate={duplicate})")

# Now test IOC extraction from the chunks
from utils.ner_extractor import NERExtractor
ner = NERExtractor()

print(f"\n--- Extracting IOCs from {len(chunks)} chunks ---")
iocs = ner.extract_from_chunks(chunks)

print("\n" + "="*80)
print("FINAL IOC RESULTS FROM DOCUMENT CHUNKS:")
print("="*80)
for ioc_type, values in sorted(iocs.items()):
    print(f"\n{ioc_type}: ({len(values)})")
    for val in values[:5]:  # Show first 5
        print(f"  - {val}")
    if len(values) > 5:
        print(f"  ... and {len(values)-5} more")

print(f"\n{'='*80}")
print(f"SUMMARY: {len(iocs)} categories, {sum(len(v) for v in iocs.values())} total IOCs")
print(f"{'='*80}\n")
