#!/usr/bin/env python
"""
Debug script for IOC extraction testing
Run this to debug custom text IOC extraction without Streamlit
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from utils.ner_extractor import NERExtractor

print("\n" + "="*80)
print("🔍 IOC EXTRACTION DEBUG TOOL")
print("="*80 + "\n")

# Initialize
print("[INIT] Creating NER Extractor...")
ner = NERExtractor()
print("[INIT] ✅ NER Extractor created\n")

# Test cases
test_cases = [
    ("Simple IP", "The attacker used IP 192.168.1.1 to probe servers."),
    ("CVE and Domain", "CVE-2021-44228 affects example.com and malicious-actor.org"),
    ("Hash", "Found malware hash d41d8cd98f00b204e9800998ecf8427e in memory"),
    ("Multiple IOCs", """
    APT28 used Cobalt Strike beacon (192.168.1.100) to compromise contoso.com.
    IOCs: 10.0.0.5, user@example.com, CVE-2024-0001, hash 356a192b7913b04c54574d18c28d46e6395428ab
    Technical Details: T1059, T1086 techniques observed.
    """),
    ("Empty", ""),
    ("No IOCs", "Just a regular sentence with no indicators of compromise."),
]

print("Testing IOC Extraction:\n")
for test_name, test_text in test_cases:
    print(f"{'─'*80}")
    print(f"Test: {test_name}")
    print(f"Input: {test_text[:100]}..." if len(test_text) > 100 else f"Input: {test_text}")
    print(f"Text length: {len(test_text)} chars")
    print()
    
    try:
        print("[EXTRACT] Calling ner.extract()...")
        result = ner.extract(test_text)
        
        if result:
            print(f"[RESULT] ✅ Found {len(result)} IOC categories:")
            for ioc_type, values in result.items():
                print(f"  • {ioc_type}: {values}")
        else:
            print(f"[RESULT] ⚠️ No IOCs found")
    except Exception as e:
        print(f"[ERROR] ❌ Extraction failed: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
    
    print()

print("\n" + "="*80)
print("✅ Debug tool completed. Check console output for [DEBUG], [ERROR] tags.")
print("="*80)
