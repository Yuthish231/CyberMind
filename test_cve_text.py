from utils.ner_extractor import NERExtractor

# Test what you entered  
test_text = "CVE"

ner = NERExtractor()
print(f"\nTesting: '{test_text}'")
result = ner.extract(test_text)
print(f"\nResult: {result}")
print(f"IOCs found: {len(result)} categories")

# Now test with actual CVE format
test_cve = "CVE-2021-44228"
print(f"\n\nTesting proper CVE: '{test_cve}'")
result2 = ner.extract(test_cve)
print(f"\nResult: {result2}")

# Test with valid text
print("\n\n" + "="*80)
test_threat = "APT28 used IP 192.168.1.1 and CVE-2021-44228 in attack"
print(f"Testing with threat text: '{test_threat}'")
result3 = ner.extract(test_threat)
print(f"\nResult: {result3}")
