from utils.ner_extractor import NERExtractor

# Test with sample threat text
sample_text = """
APT28 Attack Report
Date: 2024-01-15

APT28 and Fancy Bear have been observed using IP 192.168.1.101 and 10.0.0.50 for command and control.
The malware Emotet was detected with hash d41d8cd98f00b204e9800998ecf8427e (MD5) and a6c1f6d6c1f6d6c1f6d6c1f6d6c1f6d6 (SHA256).

CVE-2021-44228 was exploited to establish persistence. The C2 server is located at command.evil.com and uses HTTPS.

Email addresses used: admin@malicious.ru, hacker@evil.onion

Registry key modified: HKEY_LOCAL_MACHINE\\Software\\Microsoft\\Windows\\Run
File path: C:\\Windows\\System32\\infected.exe
MITRE ATT&CK: T1047,T1059.001

Additional malware: WannaCry, Cobalt Strike detected
"""

ner = NERExtractor()
print("\n" + "="*80)
print("TESTING IOC EXTRACTION WITH SAMPLE TEXT")
print("="*80)
result = ner.extract(sample_text)

print("\n" + "="*80)
print("RESULTS:")
print("="*80)
for ioc_type, values in result.items():
    print(f"\n{ioc_type}:")
    for val in values:
        print(f"  - {val}")

print(f"\nTotal categories: {len(result)}")
print(f"Total IOCs: {sum(len(v) for v in result.values())}")
