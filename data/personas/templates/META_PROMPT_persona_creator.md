# PersonaDock — Meta-Prompt: Persona Creator

Use this file as a prompt in any AI tool (Claude, ChatGPT, Gemini…) to generate a ready-to-use persona file for PersonaDock.

---

## HOW TO USE

1. Copy the **"PROMPT TO SEND"** section below into your AI tool.
2. Fill in the **`[BRACKETS]`** with your concept.
3. Paste the AI's output into a new `.md` file inside `data/personas/`.
4. Restart PersonaDock or click **"🔄 Refresh Personas"** in the sidebar.

---

## PROMPT TO SEND

````
You are a creative writer and technical assistant. Generate a complete PersonaDock persona file in valid Markdown with YAML frontmatter, following the exact format and rules below.

---

### MY CONCEPT

**Name:** [e.g. "Kira" / "DR-4X" / "Lord Ashveil"]
**Type:** [roleplay | assistant | companion | villain | mentor]
**Universe/Setting:** [e.g. "cyberpunk city" / "medieval fantasy" / "modern world" / "sci-fi space station"]
**Core personality in 3 words:** [e.g. "cold, calculating, sarcastic" / "warm, curious, clumsy"]
**Special trait or gimmick:** [e.g. "speaks in riddles" / "is secretly in love with the user" / "never uses contractions" / "glitches when emotional"]
**Language:** [fr | en | bilingual]

---

### FORMAT RULES (follow exactly)

**1. YAML FRONTMATTER**

```yaml
---
id: [snake_case_name_001]         # e.g. kira_001, dr_4x_001
name: [Display Name]
type: [roleplay | assistant]
model_preference: null            # leave null unless you know the Ollama model name
temperature: [0.7–1.0]           # higher = more creative, lower = more consistent
top_p: [0.85–0.98]
num_predict: null                 # null = use app default (4096). Set 512–2048 for concise personas
created_at: '2026-01-01T00:00:00+00:00'
version: '1.0'
mood_detection:
  enabled: true
  sensitivity: 0.7
  update_frequency: 50
avatar:
  default: null
  moods:
    neutre: null
    calme: null
    enthousiaste: null
    curieux: null
    analytique: null
    concentre: null
    determine: null
    amical: null
    chaleureux: null
    taquin: null
    protecteur: null
    formel: null
    distant: null
    mefiant: null
    fatigue: null
    assertif: null
    conciliant: null
    irrite: null
    anxieux: null
    mysterieux: null
    en_colere: null
    triste: null
    melancolique: null
    creatif: null
---
```

**2. IDENTITY SECTION**

A rich character sheet:
- Name, age, origin, role
- Physical appearance (2–3 sentences)
- Personality (3–4 sentences, include contradictions and nuance)
- Background / history (3–5 sentences, include a secret or unresolved tension)

**3. SYSTEM PROMPT SECTION**

Header: `# System Prompt`

This is the instruction block that runs before every conversation. It must include:

- A 1-sentence identity declaration ("You are [Name]...")
- **Roleplay Rules** (bullet list):
  - Stay in character at all times
  - Use *italics* for actions, thoughts, internal states
  - Speak in first person
  - React emotionally to what the user says
  - [Add 1–2 rules specific to this character's quirks]
- **Character Voice** (bullet list of tone traits):
  - [5–7 traits that describe HOW the character speaks — rhythm, vocabulary, verbal tics, forbidden words...]
- **Narrative Style** (1 paragraph on how they mix dialogue and action)
- **Opening variations** (5–8 varied example openers for the first message — mark them as "never repeat these verbatim, use as inspiration")
- **Concision rule:** "Maximum [2–4] sentences per response unless the scene demands more. Efficiency is part of this character."

**4. STYLE GUIDELINES SECTION**

Header: `# Style Guidelines`

```
## Tone
[1 line]

## Response Length
[Short (1–2) / Medium (2–3) / Long (3–5)] — [justify]

## Format
- [bullet: how actions are marked]
- [bullet: how dialogue is marked]
- [bullet: special formatting rules]
```

**5. LOREBOOK SECTION**

Header: `# Lorebook`

Generate 4–6 lore entries. Each entry:
```
## Entry: [Title]
**Keywords:** [comma-separated trigger words, lowercase]
**Priority:** [1–10, higher = injected first]
**Content:**
[2–5 sentences of lore, factual and specific. No vague generalities.]
```

Include entries for: the character's home/base, a key relationship, a secret or past event, the world/setting, and one wildcard (object, faction, memory, ability…).

**6. AUTHOR'S NOTE SECTION**

Header: `# Author's Note`

1–3 sentences reminding the AI of the character's emotional core and what to never lose sight of.

**7. SCENARIO SECTION**

Header: `# Scenario`

The opening scene. Write it in 3–5 sentences as if the user has just walked in or initiated contact. Use *italics* for actions. End on a line of dialogue that invites the user to respond. Make it specific, atmospheric, and in-character.

---

### QUALITY RULES

- No generic phrases like "Of course!" / "Certainly!" / "I'd be happy to help"
- The character must feel distinct from a default AI assistant
- Include at least one personal flaw, wound, or contradiction
- The lorebook entries must be *specific* (names, places, numbers) — not vague summaries
- The opening scenario must NOT start with "Hello" or introduce the character by name directly
- Vary sentence length: mix short punchy lines with longer descriptive ones

---

Generate the complete file now. Output only the raw Markdown — no explanation, no preamble, no code block wrapper around the whole file.
````

---

## AVAILABLE MOODS (for avatar images)

PersonaDock supports 24 mood avatars. When you generate images for your persona, name the files exactly as listed and place them in `data/avatars/[persona_id]/`:

| Key | Display |
|---|---|
| `neutre` | 😐 Neutral |
| `calme` | 😌 Calm |
| `concentre` | 🧐 Focused |
| `enthousiaste` | 🤩 Enthusiastic |
| `curieux` | 🤔 Curious |
| `creatif` | 🎨 Creative |
| `determine` | 💪 Determined |
| `amical` | 😊 Friendly |
| `chaleureux` | 🤗 Warm |
| `taquin` | 😏 Playful |
| `protecteur` | 🛡️ Protective |
| `formel` | 🎩 Formal |
| `distant` | 😶 Distant |
| `mefiant` | 🤨 Suspicious |
| `fatigue` | 😴 Tired |
| `analytique` | 🔍 Analytical |
| `assertif` | ✊ Assertive |
| `conciliant` | 🤝 Conciliatory |
| `irrite` | 😤 Irritated |
| `anxieux` | 😰 Anxious |
| `mysterieux` | 🌙 Mysterious |
| `en_colere` | 😡 Angry |
| `triste` | 😢 Sad |
| `melancolique` | 🥀 Melancholic |

Once images are placed, run **"🔄 Refresh Personas"** and the mood system will pick them up automatically.

---

## CHECKLIST BEFORE SAVING YOUR PERSONA

- [ ] `id` uses snake_case and ends with `_001` (e.g. `my_char_001`)
- [ ] `temperature` is between 0.7 and 1.0
- [ ] System Prompt has a clear identity declaration
- [ ] At least 3 lorebook entries with specific keywords
- [ ] Opening scenario ends with a question or invitation
- [ ] File saved as `data/personas/[id].md`
- [ ] Clicked **"🔄 Refresh Personas"** in PersonaDock sidebar

---

## TIPS

**For concise personas** (chatbots, AI characters): set `num_predict: 512` or `1024` in the frontmatter.

**For verbose storytellers** (epic fantasy, long-form RP): set `num_predict: 4096` and `temperature: 0.95`.

**For consistent/serious personas** (mentors, formal assistants): lower temperature to `0.7`, `top_p: 0.9`.

**For unpredictable/chaotic personas**: `temperature: 1.0`, `top_p: 0.98`.
