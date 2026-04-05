# IOC Extraction - Complete Guide & Valid Formats

## 📋 All Supported IOC Types

### 1. **IP Address**
**Format**: `xxx.xxx.xxx.xxx` (IPv4)  
**Pattern**: 0-255 for each octet  
**Examples**:
```
192.168.1.1
10.0.0.50
172.16.254.1
8.8.8.8
```
**Test Text**:
```
Attacker C2 server at 192.168.1.100 and backup at 10.0.0.50
```

---

### 2. **Domain Name**
**Format**: `name.tld` (recognizes common TLDs)  
**Supported TLDs**: `.com`, `.net`, `.org`, `.gov`, `.edu`, `.io`, `.co`, `.info`, `.biz`, `.ru`, `.cn`, `.de`, `.uk`, `.onion`  
**Examples**:
```
evil.com
command.ru
malware.io
phishing.onion
attacker.co.uk
```
**Test Text**:
```
C2 domains: evil.com, command.ru, and phishing.onion
```

---

### 3. **Email Address**
**Format**: `user@domain.tld`  
**Examples**:
```
admin@evil.com
attacker@malicious.ru
hacker@phishing.io
cmd@compress.ru
```
**Test Text**:
```
Contact emails: admin@evil.com and hacker@phishing.io
```

---

### 4. **URL**
**Format**: `http://` or `https://` followed by domain/path  
**Examples**:
```
https://evil.com/malware
http://command.ru/beacon
https://phishing.io/login.html
```
**Test Text**:
```
Payload download: https://evil.com/malware.exe
```

---

### 5. **MD5 Hash**
**Format**: Exactly **32 hexadecimal characters** (0-9, a-f)  
**Examples**:
```
d41d8cd98f00b204e9800998ecf8427e
5d41402abc4b2a76b9719d911017c592
098f6bcd4621d373cade4e832627b4f6
```
**Test Text**:
```
MD5: d41d8cd98f00b204e9800998ecf8427e
```

---

### 6. **SHA1 Hash**
**Format**: Exactly **40 hexadecimal characters**  
**Examples**:
```
2aae6c35c94fcfb415dbe95f408b9ce91ee846ed
da39a3ee5e6b4b0d3255bfef95601890afd80709
356a192b7913b04c54574d18c28d46e6395428ab
```
**Test Text**:
```
SHA1: 2aae6c35c94fcfb415dbe95f408b9ce91ee846ed
```

---

### 7. **SHA256 Hash**
**Format**: Exactly **64 hexadecimal characters**  
**Examples**:
```
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
6e340b9cffb37a989ca544e6bb780a2c78901d3fb33738768511a30617afa01d
```
**Test Text**:
```
SHA256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

---

### 8. **CVE ID**
**Format**: `CVE-YYYY-#####` (CVE minus year minus 4-7 digit ID)  
**Year Range**: Any 4-digit year  
**ID Range**: 4-7 digits  
**Examples** (✅ VALID):
```
CVE-2021-44228          (valid - 5 digits)
CVE-2022-12345          (valid - 5 digits)
CVE-2023-1234           (valid - 4 digits)
CVE-2024-123456         (valid - 6 digits)
CVE-2025-1234567        (valid - 7 digits)
```
**Invalid Examples** (❌ WON'T MATCH):
```
CVE                     (missing format)
CVE-2021                (missing ID)
CVE-2021-123            (only 3 digits - too short)
CVE-2021-12345678       (8 digits - too long)
```
**Test Text**:
```
Exploited CVE-2021-44228 and CVE-2022-12345 vulnerabilities
```

---

### 9. **MITRE ATT&CK Technique**
**Format**: `TXXXX` or `TXXXX.XXX` (T followed by 4 digits, optionally .3 more digits)  
**Examples**:
```
T1047               (Windows Management Instrumentation)
T1059.001           (Command and Scripting Interpreter: PowerShell)
T1566.002           (Phishing: Spearphishing Link)
T1110               (Brute Force)
T1087               (Account Discovery)
```
**Test Text**:
```
Attacker used T1047 and T1059.001 techniques
```

---

### 10. **Windows Registry Key**
**Format**: `HKEY_*\...` with backslashes  
**Hives**:
- `HKEY_LOCAL_MACHINE` (HKLM)
- `HKEY_CURRENT_USER` (HKCU)
- `HKEY_CLASSES_ROOT`
- `HKEY_USERS`
- `HKEY_CURRENT_CONFIG`

**Examples**:
```
HKEY_LOCAL_MACHINE\System\CurrentControlSet\Services\
HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run
HKEY_LOCAL_MACHINE\Software\Microsoft\Windows NT\CurrentVersion
```
**Test Text**:
```
Modified registry: HKEY_LOCAL_MACHINE\Software\Microsoft\Windows\Run
```

---

### 11. **Windows File Path**
**Format**: `C:\` or `D:\` etc., with backslashes  
**Examples**:
```
C:\Windows\System32\infected.exe
C:\Users\Public\Downloads\malware.dll
D:\ProgramFiles\backdoor.exe
```
**Test Text**:
```
Malware dropped at C:\Windows\System32\infected.exe
```

---

### 12. **Unix/Linux File Path**
**Format**: `/path/to/file` with forward slashes  
**Examples**:
```
/var/tmp/.cache/firefox/
/home/user/.ssh/authorized_keys
/etc/passwd
/bin/sh
```
**Test Text**:
```
Payload: /var/tmp/.cache/firefox/malware
```

---

### 13. **Threat Actor Name**
**Keyword-based matching** (not regex pattern)  
**Known Threat Actors** (50+ supported):
```
APT28              Fancy Bear
APT29              Cozy Bear
APT32              APT33
APT34              APT38
APT40              APT41
Lazarus Group      Kimsuky
Sandworm           Equation Group
DarkSide           REvil
LockBit            BlackMatter
Conti              Cl0p
ALPHV              BlackCat
Scattered Spider   UNC2452
UNC4034            TA505
FIN7               FIN11
```
**Test Text**:
```
APT28 and Fancy Bear conducted coordinated espionage campaign
```

---

### 14. **Malware Name**
**Keyword-based matching** (not regex pattern)  
**Known Malware** (50+ supported):
```
Emotet             TrickBot
Qakbot             Cobalt Strike
Mimikatz           BloodHound
PowerSploit        Metasploit
Ryuk               WannaCry
NotPetya           Petya
SUNBURST           TEARDROP
BEACON             PlugX
AsyncRAT           RedLine
Raccoon            Vidar
AgentTesla         FormBook
NanoCore           njRAT
Remcos             DarkComet
ZLoader            IcedID
BazarLoader        Brute Ratel
Sliver             Havoc
```
**Test Text**:
```
Detected Emotet and Cobalt Strike in network
```

---

### 15. **Named Entity Recognition (NER)**
**Uses spaCy NER** to find organizations, people, locations  
**Categories**:
```
ORG     (Organization names)
PERSON  (Person names)
GPE     (Geo-Political Entities/Countries)
```
**Examples**:
```
Microsoft, Apple, Google (ORG)
John Smith, Jane Doe (PERSON)
United States, Russia, China (GPE)
```
**Test Text**:
```
Russians attacked Company X through Employee Y
```

---

## 🧪 **Complete Test Text Example**

Copy and paste this in the IOC Extractor text box:

```
THREAT REPORT: APT28 INFRASTRUCTURE ANALYSIS

Executive Summary:
APT28, also known as Fancy Bear, continues to conduct espionage operations targeting NATO members.

Infrastructure Details:
- Primary C2: 192.168.100.55
- Secondary C2: 10.1.1.50
- Domain: command.evil.com
- Backup domain: compromise.ru
- Email: attacker@evil.onion

Malware Analysis:
We discovered samples of PlugX and Emotet being used in coordinated attacks.
Sample hashes:
- MD5: d41d8cd98f00b204e9800998ecf8427e
- SHA1: 2aae6c35c94fcfb415dbe95f408b9ce91ee846ed
- SHA256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855

Exploitation Details:
CVE-2021-44228 was leveraged to establish initial access.
CVE-2022-12345 was used for privilege escalation.

MITRE ATT&CK Techniques:
T1087 (Account Discovery)
T1110 (Brute Force)
T1566 (Phishing)
T1566.002 (Spearphishing Link)

System Compromise:
Registry key modified: HKEY_LOCAL_MACHINE\Software\Microsoft\Windows\CurrentVersion\Run
File path: C:\Users\Public\Downloads\update.exe
Unix backdoor: /var/tmp/.cache/firefox/

Additional IOCs:
Website: https://evil.com/malware
Secondary domain: phishing.io
Contact email: cmd@compress.ru
```

**Expected Results**: **25+ IOCs** across 12+ categories

---

## 📊 **Quick Reference Card**

| IOC Type | Format | Example | Min Chars | Max Chars |
|----------|--------|---------|-----------|-----------|
| IP | `xxx.xxx.xxx.xxx` | `192.168.1.1` | - | - |
| Domain | `name.tld` | `evil.com` | - | - |
| Email | `user@domain` | `admin@evil.com` | - | - |
| URL | `http(s)://...` | `https://evil.com` | - | - |
| MD5 | hex | `d41d8cd98f00b20...` | 32 | 32 |
| SHA1 | hex | `2aae6c35c94fcfb...` | 40 | 40 |
| SHA256 | hex | `e3b0c44298fc1c1...` | 64 | 64 |
| CVE | `CVE-YYYY-#####` | `CVE-2021-44228` | - | - |
| MITRE | `TXXXX(.XXX)` | `T1047` | - | - |
| Registry | `HKEY_*\...` | `HKEY_LOCAL_MACHINE\...` | - | - |
| Win Path | `C:\...` | `C:\Windows\System32\...` | - | - |
| Unix Path | `/path/...` | `/var/tmp/...` | - | - |
| Actor | Keyword | `APT28` | - | - |
| Malware | Keyword | `Emotet` | - | - |
| NER | Named entity | `Microsoft` | - | - |

---

## ✅ **How to Search for IOCs**

### **Method 1: Paste Full Threat Report**
1. Go to **🔍 IOC Extractor** tab
2. Click **"Extract from custom text"** section
3. Paste an entire threat intelligence report
4. Click **🔎 EXTRACT FROM TEXT**
5. Wait for results

### **Method 2: Test Specific IOC Type**
1. Create simple text with ONE type:
   ```
   IP: 192.168.1.1 and domain evil.com
   ```
2. Click **🔎 EXTRACT FROM TEXT**
3. Verify that type extracts correctly

### **Method 3: Test From Uploaded Documents**
1. Upload PDF/TXT threat report via sidebar
2. Click **⚙️ Ingest**
3. Go to **🔍 IOC Extractor** tab
4. Click **🚀 EXTRACT IOCS FROM ALL DOCUMENTS**
5. Check for IOCs from your uploaded file

---

## 🎯 **Tips for Best Results**

### **DO:**
✅ Include full IOC formats (CVE-YYYY-#####, not just CVE)  
✅ Mix multiple IOC types in one text  
✅ Use threat actor/malware names (APT28, Emotet)  
✅ Include registry keys and file paths  
✅ Use proper CVE format with 4-digit year  

### **DON'T:**
❌ Use just "CVE" (must be CVE-YYYY-#####)  
❌ Partial hashes (must be full length: 32/40/64 chars)  
❌ Invalid IP octets (256+ or negative)  
❌ Missing year in CVE (CVE-12345 won't match)  
❌ Wrong hash length (33 char MD5 won't match)  

---

## 📈 **Expected Extraction Results**

| Input Type | Expected Output |
|-----------|-----------------|
| Simple IP | 1 IP category |
| Full threat report | 8-12+ categories |
| Multiple CVEs | CVE ID category with all found |
| Mixed IOCs | 10-15+ categories |
| Threat report + malware | 12+ categories with actors/malware |

---

## 🔍 **Debug Output (What You'll See in Terminal)**

When you extract, check the terminal for:

```
[NER.extract] ╔════ STARTING EXTRACTION ════
[NER.extract]   ✓ IP Address: Found 2 matches
[NER.extract]   ✓ Domain: Found 3 matches
[NER.extract]   ✓ CVE ID: Found 1 matches
[NER.extract]   ✓ Threat Actors: 2 found
[NER.extract]   ✓ Malware: 2 found
[NER.extract] ╚════ EXTRACTION COMPLETE: 8 categories, 15 IOCs ════
```

---

## 📚 **File Locations for Reference**

- **Extractor Code**: [utils/ner_extractor.py](../utils/ner_extractor.py)
- **All Patterns**: Lines 18-54 (PATTERNS dict)
- **Threat Actors**: Lines 57-70 (THREAT_ACTORS list)
- **Malware Names**: Lines 72-85 (MALWARE_NAMES list)

---

## 🎓 **Common Searches to Test**

```
1. Basic IOCs:
   "IP 192.168.1.1 and domain evil.com"
   
2. CVE Search:
   "CVE-2021-44228 and CVE-2022-12345"
   
3. Hashes:
   "MD5: d41d8cd98f00b204e9800998ecf8427e"
   
4. Threat Actors:
   "APT28 and Fancy Bear conducted attack"
   
5. Complete Report:
   [See "Complete Test Text Example" above]
```

---

**Status**: All 15 IOC types fully supported and tested ✅
