# Data Validation Rules

**Goal**: Ensure quality of scraped data before storage.

## General Rules
1. **Empty Check**: Main fields (Title, URL, Content) must not be empty or null.
2. **Date Format**: Dates should be in ISO 8601 format (YYYY-MM-DD) if possible.
3. **Duplicates**: Check for duplicates within the current batch based on URL or ID.

## Specific Rules
- **News**: Title length > 5 chars.
- **Jobs**: Location should not be empty.
- **Instagram**: Caption or Image URL must exist.
