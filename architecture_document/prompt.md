
## Key Prompts

### Planning Prompt
```python
f"""Analyze conversation and decide next action.

State: {state}
User Info: {user_info}
History: {last_4_messages}
User Message: {message}

Return JSON:
{{"action": "EXTRACT_INFO|CHECK_ELIGIBILITY|GET_DETAILS|CLARIFY|COMPLETE",
  "reasoning": "...",
  "missing_fields": [...]}}"""
```

### Response Generation Prompt
```python
f"""Generate response in {language}.

Instruction: {instruction}

CRITICAL:
- ONLY {language} - no English
- No translations
- Conversational tone

Response:"""
```

### Extraction Prompt
```python
f"""Extract from: "{message}"

Return JSON:
{{"age": number/null,
  "state": "name"/null,
  "income": number/null,
  "category": "General/SC/ST/OBC"/null,
  "gender": "male/female/other"/null}}"""
```
