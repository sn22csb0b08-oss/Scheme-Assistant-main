## Decision Flow

```text
User Message
    ↓
[Contains personal details?] ──YES──> EXTRACT_INFO
    ↓ NO
[Asking about scheme?] ──YES──> GET_DETAILS
    ↓ NO
[Have all required info?] ──YES──> CHECK_ELIGIBILITY
    ↓ NO
CLARIFY (ask for missing info)
