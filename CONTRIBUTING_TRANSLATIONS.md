# Contributing Translations

Thank you for your interest in translating the PokeBot! 

## How to add a new language

1. Fork this repository
2. Go to the `languages/` folder
3. Copy `en.json` or `it.json`
4. Rename it to your language code (e.g., `es.json` for Spanish, `fr.json` for French, `de.json` for German)
5. Translate all the text strings, keeping the special markers like `{user}`, `{duration}`, `{minutes}` etc. exactly as they are
6. Update the `language_name` field with your language name and flag emoji
7. Test your translation if possible
8. Submit a Pull Request with:
   - Title: "Add [Language Name] translation"
   - Description: Mention which language you added

## Important notes

- **DO NOT** translate:
  - Placeholder markers like `{user}`, `{poker}`, `{duration}`, `{minutes}`, etc.
  - Command names (they stay in English)
  - File names (keep the language code format)

- **DO** translate:
  - All user-facing messages
  - Error messages
  - Help text
  - Emojis can be changed if culturally appropriate

## Example

Create `languages/es.json`:
```json
{
  "language_name": "Español 🇪🇸",
  "language_set": "✅ Idioma establecido en: **Español**!",
  "poke_disabled_by_user": "🔕 {user} ha desactivado los pokes!\nInténtalo de nuevo en **{minutes} minutos**.",
  ...
}
```

## File structure

```
PokeBot/
├── languages/
│   ├── it.json   (Italian)
│   ├── en.json   (English)
│   └── [your-lang].json
```

## Supported Languages

Currently supported:
- 🇮🇹 Italian (`it.json`)
- 🇬🇧 English (`en.json`)

Want to add yours? We welcome contributions for:
- 🇪🇸 Spanish (`es.json`)
- 🇫🇷 French (`fr.json`)
- 🇩🇪 German (`de.json`)
- 🇵🇹 Portuguese (`pt.json`)
- 🇷🇺 Russian (`ru.json`)
- 🇯🇵 Japanese (`ja.json`)
- 🇨🇳 Chinese (`zh.json`)
- And many more!

## After adding your translation

Once your PR is merged, users will be able to select your language with `/set_language`!

## Questions?

Open an issue if you need help with the translation process.
