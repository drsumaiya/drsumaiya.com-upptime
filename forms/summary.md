# 📋 Lead Intake & Form Health Summary

**Last Probe Run:** `2026-12-26 23:26:48 UTC`  
**Total Targets:** 4 | **Passed:** 3 | **Failed:** 1

| Form Target | Page Status | Submission Route | Assets Verified | Health |
| :--- | :---: | :---: | :---: | :---: |
| [DrSumaiya - Consultation Inquiry Form](https://drsumaiya.com/inquiry-form/) | HTTP 200 (1259.42ms) | `OPTIONS` 200 | 3 assets | 🟢 **PASS** |
| [DrSumaiya - Patient History Form](https://drsumaiya.com/form/) | HTTP 200 (961.51ms) | Iframe HTTP 200 | 1 assets | 🔴 **FAIL** |
| [IQS - Admissions & Course Inquiry Form](https://iqs.org.in/inquiry/) | HTTP 200 (425.22ms) | `OPTIONS` 200 | 0 assets | 🟢 **PASS** |
| [Hifz Focus - Student Onboarding Form](https://hifz.iqs.org.in/onboarding) | HTTP 200 (102.43ms) | Client-side | 6 assets | 🟢 **PASS** |

## Detailed Target Breakdown

### DrSumaiya - Consultation Inquiry Form
- **URL:** https://drsumaiya.com/inquiry-form/
- **DOM Container Status:** `PASS`
- **Inputs Checked:** `PASS`
- **REST Submission Route:** `https://drsumaiya.com/wp-json/nutricare/v1/submit` (OPTIONS -> HTTP 200, Allow: `POST`)

### DrSumaiya - Patient History Form
- **URL:** https://drsumaiya.com/form/
- **DOM Container Status:** `FAIL`
- **Inputs Checked:** `PASS`
- **Embedded Form Target:** `https://docs.google.com/forms/d/e/1FAIpQLSdOnU6NJUiOTLHouIEhRpnqIUiNV40TfUqFLdtuflvUulLkAg/viewform?embedded=true` (HTTP 200)

> [!CAUTION]
> - ⚠️ DOM missing expected form container matching /id=["\']formIframe["\']/

### IQS - Admissions & Course Inquiry Form
- **URL:** https://iqs.org.in/inquiry/
- **DOM Container Status:** `PASS`
- **Inputs Checked:** `PASS`
- **REST Submission Route:** `https://iqs.org.in/wp-json/iqs/v1/inquiry` (OPTIONS -> HTTP 200, Allow: `POST`)

### Hifz Focus - Student Onboarding Form
- **URL:** https://hifz.iqs.org.in/onboarding
- **DOM Container Status:** `PASS`
- **Inputs Checked:** `PASS`

