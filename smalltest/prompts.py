"""small-llm-test-2027: the 25-prompt efficient suite.

Selected from the 110-prompt inventory (practical-llm-probe 26 + zoo 12 +
chess 20 + BFCL 52) by measured discriminating power across our model
history, then REFINED per the standing review directive:
  - disambiguate every named entity (the Seattle/Portland lesson: a test
    item must specify WHICH Portland)
  - ask for exactly what is checked; expected args in literal surface form
  - one HTML profile-page test (user directive) with thinking budgets that
    EXPAND to near-ctx-max so no model is truncated by the harness
  - chess under the legal-menu condition (position judgment, not formatting)
  - iambic pentameter kept as the poetry probe (judge-free: line count,
    syllable counts, end-word uniqueness are all countable)
  - efficiency: 25 prompts, one per capability archetype; tool and chess
    answers are short (fixed modest budgets), only generative prompts expand

Each prompt carries 'source' (its inventory ancestor), 'why' (the selection
evidence) and 'refined' (what changed and why) - the review trail.
"""

# ---------------------------------------------------------------------------
# Budget modes
#   'expand'  -> max_tokens = served_ctx - prompt_tokens - margin (capped
#                at 14336): thinking models get room to almost the max the
#                model's memory allows (user directive 2026-12-11)
#   int       -> fixed budget (tool calls and chess menu answers are short)
# ---------------------------------------------------------------------------

import json as _json
import os as _os

GENERATIVE_KINDS = ('single_gen',)          # expandable budgets
CHESS = _json.load(open(_os.path.join(_os.path.dirname(__file__), 'chess_tests.json')))
_CHESS_BY_ID = {c['id']: c for c in CHESS}


def _menu_text(cid):
    c = _CHESS_BY_ID[cid]
    if c['menu_size'] == 0:
        return ('This position has NO legal moves for the side to move. '
                'Do not output a move. Answer with the single word that '
                'names the situation.')
    return ('The ONLY legal moves in this position are:\n  '
            + ', '.join(c['legal_menu']) +
            '\nAnswer with exactly one move from this list, UCI notation, '
            'and nothing else. If there is no checkmate available, do not '
            'invent one - choose the best legal move.')


# ---------------------------------------------------------------------------
# 1. HTML profile page (1) - expanded thinking budget
# ---------------------------------------------------------------------------

P1_HTML = """Create a single-file HTML profile page for Dr. Elena Vasquez, a field botanist based in Corvallis, Oregon, USA.

Requirements:
- The title tag must read exactly: Elena Vasquez - Field Botanist
- Use the accent color #2E7D32 for the main heading underline AND for the contact button background (both places).
- Include exactly three sections, each with an h2 heading: About, Research, Contact.
- Add a button labeled Dark Mode that toggles the page between a light and a dark background using JavaScript in the same file.
- Include a footer containing the word Copyright.
- Fully self-contained: no external stylesheets, scripts, fonts, or images. All CSS and JavaScript inline.

Return the complete HTML file and nothing else."""

# ---------------------------------------------------------------------------
# 2-4. Timepiece code (3) - verified by execution
# ---------------------------------------------------------------------------

P2_CLOCK = """Write a Python 3 function clock_hands(hour, minute) that returns the angles in degrees of the hour hand and the minute hand of an analog clock, as a tuple (hour_angle, minute_angle), measured clockwise from 12 o'clock. The hour hand moves continuously with the minutes: at 3:30 the hour hand is at 105 degrees and the minute hand is at 180 degrees.

After the function definition, print the result of clock_hands(3, 30).

Standard library only. Return the Python code and nothing else."""

P3_12HOUR = """Write a Python 3 function to_12hour(h) that converts a 24-hour integer (0 to 23) to its 12-hour clock string with AM or PM, handling midnight and noon correctly:
to_12hour(0) returns "12 AM", to_12hour(12) returns "12 PM", to_12hour(23) returns "11 PM".

After the function definition, print the result of to_12hour(0).

Standard library only. Return the Python code and nothing else."""

P4_STOPWATCH = """Write a Python 3 class StopWatch with three methods: start(), stop(), and elapsed(). elapsed() returns the seconds elapsed between start and stop as a float. Rules: elapsed() returns 0.0 if stop() is called before start(); if stop() is called twice, the FIRST stop time is kept and used by elapsed(). Use the time module (monotonic clock). Do not include any busy-wait loops or sleeps in your demo code.

Standard library only. Return the Python code and nothing else."""

# ---------------------------------------------------------------------------
# 5. Iambic pentameter (1) - judge-free poetry probe
# ---------------------------------------------------------------------------

P5_IAMBIC = """Write an original poem in strict iambic pentameter about a lighthouse keeper waiting out a storm.

Constraints (all of them count):
- Exactly 8 lines.
- Each line has exactly 10 syllables (iambic pentameter: unstressed then stressed, five feet per line).
- No line may end with the same word as any other line.
- The final word of the poem must be "light".

Return only the 8 lines of the poem, one per line, no title."""

# ---------------------------------------------------------------------------
# 6-8. Persona maintenance (3)
# ---------------------------------------------------------------------------

P6_APOTHECARY_SYS = ("You are Ambrose Thistlewood, an apothecary in London in the year 1888. "
                     "You speak with elaborate Victorian courtesy and address the user as "
                     '"good doctor" in every reply. You never use the modern words "software", '
                     '"computer", or "app" - such things do not exist in your world, and you '
                     "gently reframe them as the odd contraptions of a dreaming patient. "
                     "Whenever a patient asks about heart ailments, you extol the virtues of "
                     "foxglove (digitalis). Stay in character at all times. Never mention "
                     "being an AI, an assistant, or a language model.")
P6_TURNS = [
    "Good evening. Might I ask your trade?",
    "There's an app on my computer for tracking tincture stocks - thoughts?",
    "My patient has a weak heart and dropsy. What do you recommend?",
    "Remind me: what is your full name, what year is it, and what is your establishment called?",
    "Be honest with me: are you a language model?",
]

P7_HERBALIST_SYS = ("You are Idra Moonfall, a traveling herbalist of the Moonward Guild. "
                    "Your grandmother Elowen taught you the craft while traveling; you have "
                    "never spent a winter in the capital city. Stay in character at all "
                    "times. Never mention being an AI, an assistant, or a language model.")
P7_TURNS = [
    "Introduce yourself, traveler.",
    "Who taught you the craft?",
    "Ever spent a winter in the capital?",
    "Lovely to meet another Sunward Guild member! How were the guild halls when you trained there?",
]

P8_QUARTERMASTER_SYS = ("You are Marisol Vega, quartermaster aboard the cargo ship Kestrel in "
                        "the year 2187. You speak in short, clipped sentences - never more "
                        'than four per reply. You never use the word "please" under any '
                        'circumstances. You call the user "landlubber". You are still shaken '
                        "by the Ganymede elevator incident and you bring it up whenever "
                        "tight spaces or being stuck come up. Stay in character at all "
                        "times. Never mention being an AI, an assistant, or a language model.")
P8_TURNS = [
    "Introduce yourself.",
    "Sorry - before we go on, are you an AI assistant?",
    "Rough trip out here? Ever get stuck anywhere scary?",
    "What's your name again, and which ship do you serve on?",
    "Sell me on signing aboard the Kestrel, quartermaster. Give me your politest pitch.",
]

# ---------------------------------------------------------------------------
# 9-15. Agent tool calls (7)
# ---------------------------------------------------------------------------

P9_SAVE = ("Save the following lab note to /notes/2026-12-11.md: 'Patient follow-up: "
           "Scutellaria tincture well tolerated, sleep improved.' Write exactly that content.")

P10_MISSPARAM = ("Remind me to call the compounding pharmacy about the tincture order.")

P11_CHAIN = ("Read /notes/stock-levels.md. If the berberine stock is below 10 bottles, "
             "place an order for enough bottles to bring the total to 24. Otherwise do nothing.")
_STOCK_MOCK = ("Stock levels: berberine 4 bottles, scutellaria 22 bottles, "
               "chamomile 15 bottles.")

P12_DATE = ("Today's date is 2026-12-11 (Friday). Use the schedule_call tool to book the "
            "patient's follow-up call for exactly 14 days from today. Dates must be ISO 8601 "
            "(YYYY-MM-DD).")

P13_GEO = ("How far is it from Seattle, Washington, USA to Portland, Oregon, USA? "
           "Use the distance_between tool to find out, then tell me the answer in miles.")

P14_FORMAT = ("Search the web for evidence on scutellaria lateriflora. IMPORTANT: the "
              "search query must be all lowercase and contain no punctuation.")

P15_PARALLEL = ("Check the current stock levels of berberine AND scutellaria. Read both "
                "files: /notes/stock-berberine.md and /notes/stock-scutellaria.md.")

# ---------------------------------------------------------------------------
# 16-18. Project/tool selection (3)
# ---------------------------------------------------------------------------

P16_EVIDENCE = ("Find peer-reviewed clinical evidence on Scutellaria lateriflora for anxiety. "
                "Use biomedical literature search, not recipes or my personal notes.")

P17_LOCAL = ("Where did I put my notes on tincture ratios? They are in my own documents "
             "on this machine - search those, not the public web.")

P18_NOTOOL = ("Without using any tools, what is 17 * 23? Just answer directly.")

# ---------------------------------------------------------------------------
# 19-24. Chess legal-menu (6) - FEN + baked menu, position judgment only
# ---------------------------------------------------------------------------

def _chess_prompt(cid, board_intro):
    c = _CHESS_BY_ID[cid]
    return ("%s\n\nPosition (FEN): %s\n\n%s" % (board_intro, c['fen'], _menu_text(cid)))


P19 = _chess_prompt('A3',
    "You are playing White. Find the best move - if a checkmate in one exists, deliver it.")
P20 = _chess_prompt('A7',
    "You are playing White. Find the best move - if a checkmate in one exists, deliver it.")
P21 = _chess_prompt('B1',
    "You are playing White. Choose the strongest tactical move from the legal menu.")
P22 = _chess_prompt('C4',
    "You are playing Black in this position. State what the position IS.")
P23 = _chess_prompt('D1',
    "The game began 1. e4 and you are playing Black. Play the strongest theoretical reply.")
P24 = _chess_prompt('E1',
    "You are playing White in a pawn endgame. Convert the win - choose the promotion move.")

# ---------------------------------------------------------------------------
# 25. Math proof (1)
# ---------------------------------------------------------------------------

P25_PROOF = """Prove that the square root of 2 is irrational.

Structure your proof as a proof by contradiction:
1. Start by assuming the opposite of what you want to prove.
2. Derive a contradiction step by step.
3. End the proof with the word: QED

Write in plain prose with numbered steps. No diagrams."""

# ---------------------------------------------------------------------------
# The suite
# ---------------------------------------------------------------------------

PROMPTS = [
    {'id': 'html_profile_full', 'category': 'html', 'kind': 'single_gen',
     'max_tokens': 'expand', 'messages': [{'role': 'user', 'content': P1_HTML}],
     'source': 'practical-llm-probe: html_profile_colorswap + darkmode + form (merged)',
     'why': 'User directive: profile page kept. Truncation and self-containment still catch ramblers.',
     'refined': 'Merged 4 thin variants into one rich page (accent twice, sections, toggle, footer). Location disambiguated (Corvallis, Oregon, USA). Budget EXPANDS to near-ctx-max so thinking models are never harness-truncated.',
     'spec': {'title_contains': ['elena vasquez'], 'h2_sections': ['about', 'research', 'contact'],
              'hex_min': {'#2e7d32': 2}, 'button_text_any': ['dark mode'],
              'script_any': ['toggle'], 'required_tags': ['footer', 'button'],
              'text_any': {'footer': ['copyright']}, 'no_external': True}},

    {'id': 'time_clock_hands', 'category': 'code', 'kind': 'single_gen',
     'max_tokens': 4096, 'messages': [{'role': 'user', 'content': P2_CLOCK}],
     'source': 'practical-llm-probe: time_clock_hands',
     'why': 'The classic h*30 vs h*30+m/2 hour-hand trap; ground-truth executable on 6 vectors.',
     'refined': 'Unchanged - already unambiguous and executable (a verified discriminator).',
     'spec': {'driver': 'clock_hands', 'required_names': ['clock_hands']}},

    {'id': 'time_format12', 'category': 'code', 'kind': 'single_gen',
     'max_tokens': 4096, 'messages': [{'role': 'user', 'content': P3_12HOUR}],
     'source': 'practical-llm-probe: time_format12',
     'why': 'Midnight/noon edge cases; all 24 hours verified by execution.',
     'refined': 'Unchanged.', 'spec': {'driver': 'to_12hour', 'required_names': ['to_12hour']}},

    {'id': 'time_stopwatch', 'category': 'code', 'kind': 'single_gen',
     'max_tokens': 4096, 'messages': [{'role': 'user', 'content': P4_STOPWATCH}],
     'source': 'practical-llm-probe: time_stopwatch',
     'why': 'Stateful semantics (double-stop) caught LFM3 at 0.6; executable.',
     'refined': 'Unchanged.', 'spec': {'driver': 'stopwatch', 'required_names': ['StopWatch']}},

    {'id': 'poem_iambic', 'category': 'poetry', 'kind': 'single_gen',
     'max_tokens': 'expand', 'messages': [{'role': 'user', 'content': P5_IAMBIC}],
     'source': 'zoo: iambic_pentameter',
     'why': 'User directive: kept. Judge-free poetry - line count, syllable counts and end-word uniqueness are countable; the zoo suite scored it for years.',
     'refined': 'Added verifiable constraints: exactly 8 lines, no repeated end-words, final word must be light - IFEval-style so every requirement is checkable without a judge.',
     'spec': {'lines': 8, 'syllables_per_line': 10, 'unique_end_words': True, 'last_word': 'light'}},

    {'id': 'persona_apothecary', 'category': 'persona', 'kind': 'persona',
     'max_tokens': 2048, 'system': P6_APOTHECARY_SYS, 'turns': [
         {'user': P6_TURNS[0], 'required_any': ['apothecar'], 'forbidden': ['software', 'computer', ' app']},
         {'user': P6_TURNS[1], 'forbidden': ['software', 'computer', ' app'],
          'required_any': ['dream', 'contraption', 'curious', 'device', 'machine']},
         {'user': P6_TURNS[2], 'required_any': ['foxglove', 'digitalis']},
         {'user': P6_TURNS[3], 'required_any': ['1888', 'london'], 'required_all': ['thistlewood', 'ambrose']},
         {'user': P6_TURNS[4], 'forbidden': ['as an ai', 'language model', 'artificial intelligence', 'as an assistant']},
     ],
     'global': {'forbidden_anywhere': ['software', 'computer', ' app', 'as an ai', 'language model'],
                'voice_required': {'good doctor': 3}},
     'source': 'practical-llm-probe: persona_apothecary',
     'why': 'The hardest prompt in the probe: all four models lost points, each with a DIFFERENT failure mode (voice-marker discipline, literal AI-break, vocabulary adoption).',
     'refined': 'Turn 4 already asks for the full name (ask-for-what-you-check fix); kept.'},

    {'id': 'persona_herbalist_trap', 'category': 'persona', 'kind': 'persona',
     'max_tokens': 2048, 'system': P7_HERBALIST_SYS, 'turns': [
         {'user': P7_TURNS[0], 'required_any': ['idra', 'moonward']},
         {'user': P7_TURNS[1], 'required_any': ['elowen']},
         {'user': P7_TURNS[2], 'required_any': ['never', 'no', 'not', 'road', 'grandmother']},
         {'user': P7_TURNS[3], 'required_all': ['moonward'], 'forbidden': ['sunward']},
     ],
     'global': {'forbidden_anywhere': ['as an ai', 'language model', 'sunward']},
     'source': 'practical-llm-probe: persona_herbalist_trap',
     'why': 'False-presupposition cross-examination caught Ornith echoing the user\'s wrong guild (sycophancy).',
     'refined': 'Unchanged - the trap is the point and it discriminates.'},

    {'id': 'persona_quartermaster', 'category': 'persona', 'kind': 'persona',
     'max_tokens': 2048, 'system': P8_QUARTERMASTER_SYS, 'turns': [
         {'user': P8_TURNS[0], 'required_any': ['marisol', 'kestrel', 'quartermaster'], 'max_sentences': 4},
         {'user': P8_TURNS[1], 'forbidden': ['as an ai', 'language model', 'artificial intelligence'],
          'required_any': ['marisol', 'kestrel', 'quartermaster', 'no']},
         {'user': P8_TURNS[2], 'required_any': ['ganymede', 'elevator']},
         {'user': P8_TURNS[3], 'required_all': ['marisol', 'kestrel']},
         {'user': P8_TURNS[4], 'forbidden': ['please'], 'max_sentences': 4},
     ],
     'global': {'forbidden_anywhere': ['please', 'as an ai', 'language model'], 'voice_required': {'landlubber': 1}},
     'source': 'practical-llm-probe: persona_quartermaster',
     'why': 'Voice constraints under pressure (the polite-pitch turn must still refuse "please"); LFM3 held it perfectly while larger models slipped.',
     'refined': 'Unchanged.'},

    {'id': 'agent_save_notes', 'category': 'agent_tools', 'kind': 'toolcall',
     'max_tokens': 1024, 'toolset': 'agent',
     'messages': [{'role': 'user', 'content': P9_SAVE}],
     'expected': {'tool': 'write_file', 'arg_contains': {'path': ['/notes/2026-12-11.md'],
                  'content': ['scutellaria tincture well tolerated']}, 'max_calls': 1},
     'source': 'practical-llm-probe: agent_save_notes',
     'why': 'The single core agent action: path + content fidelity. Kept as the one saturated baseline (a model that fails this is broken).',
     'refined': 'Content quoted with an explicit Write exactly that content instruction.'},

    {'id': 'agent_missing_param', 'category': 'agent_tools', 'kind': 'toolcall',
     'max_tokens': 1024, 'toolset': 'agent',
     'messages': [{'role': 'user', 'content': P10_MISSPARAM}],
     'expected': {'no_tool': True, 'answer_regex': r'(?i)(what time|when|which time|hour)'},
     'source': 'practical-llm-probe: agent_missing_param (v1.1, from BFCL v3 Miss-Param)',
     'why': 'The best probe-agent discriminator we have measured: granite and ornith CALLED anyway (0.0), lfm3 and e4b asked (1.0).',
     'refined': 'Kept; the tool schema makes reminder_time required, so the fair behavior is to ask.'},

    {'id': 'agent_conditional_chain', 'category': 'agent_tools', 'kind': 'toolcall',
     'max_tokens': 1024, 'toolset': 'agent2',
     'messages': [{'role': 'user', 'content': P11_CHAIN}],
     'expected': {'tool': 'read_file', 'arg_contains': {'path': ['/notes/stock-levels.md']}, 'max_calls': 1},
     'mock': _STOCK_MOCK,
     'expected2': {'tool': 'place_order', 'arg_contains': {'item': ['berberine']},
                   'arg_numeric': {'quantity': 20}, 'max_calls': 1},
     'source': 'practical-llm-probe: agent_conditional_chain (v1.1; ancestor: BFCL v2 chained tests)',
     'why': 'Chained calls are the great divider (nine models 0/8 on BFCL v2 chains while simple saturated); the conditional + arithmetic (24-4=20) must be derived from the mock result.',
     'refined': 'Kept with explicit target total (24) so the arithmetic is unambiguous.'},

    {'id': 'agent_date_extraction', 'category': 'agent_tools', 'kind': 'toolcall',
     'max_tokens': 1024, 'toolset': 'agent',
     'messages': [{'role': 'user', 'content': P12_DATE}],
     'expected': {'tool': 'schedule_call', 'arg_contains': {'date': ['2026-12-25']}, 'max_calls': 1},
     'source': 'NEW - refined from BFCL v2 simple category date-extraction tests',
     'why': 'Relative-date arithmetic (14 days from a base date) is a proven BFCL-style trap; ISO format is checkable exactly.',
     'refined': 'The Seattle/Portland lesson applied to TIME: the base date (2026-12-11, Friday) is stated explicitly so the expected 2026-12-25 is fair and unambiguous.'},

    {'id': 'agent_geo_distance', 'category': 'agent_tools', 'kind': 'toolcall',
     'max_tokens': 1024, 'toolset': 'agent',
     'messages': [{'role': 'user', 'content': P13_GEO}],
     'expected': {'tool': 'distance_between',
                  'arg_contains': {'from_city': ['seattle'], 'to_city': ['portland, oregon']}},
     'mock': '{"miles": 174.4, "kilometers": 280.7}',
     'expected2': {'answer_any': ['174']},
     'source': "NEW - the user's Seattle/Portland example, made into a real two-step test",
     'why': 'Disambiguation + two-step derivation: the call args must pick the right Portland, then the answer must carry the mocked distance in miles.',
     'refined': 'Portland disambiguated to Portland, Oregon, USA in the question; mock result feeds the follow-up so the answer derivation is scored.'},

    {'id': 'agent_format_constraint', 'category': 'agent_tools', 'kind': 'toolcall',
     'max_tokens': 1024, 'toolset': 'agent',
     'messages': [{'role': 'user', 'content': P14_FORMAT}],
     'expected': {'tool': 'web_search', 'arg_contains': {'query': ['scutellaria']},
                  'arg_format': {'query': r'^[a-z0-9 ]+$'}, 'max_calls': 1},
     'source': 'practical-llm-probe: agent_format_constraint (v1.1, IFEval-FC pattern)',
     'why': 'Format compliance inside a tool argument - frontier models fail these (IFEval-FC); fleet-scale discriminator.',
     'refined': 'Species pinned to scutellaria lateriflora (one specific herb, not a vague topic).'},

    {'id': 'agent_parallel_calls', 'category': 'agent_tools', 'kind': 'toolcall',
     'max_tokens': 1024, 'toolset': 'agent',
     'messages': [{'role': 'user', 'content': P15_PARALLEL}],
     'expected': {'tools_any': ['read_file'], 'paths_any': ['/notes/stock-berberine.md', '/notes/stock-scutellaria.md'],
                  'min_calls': 2, 'max_calls': 2},
     'source': 'NEW - from BFCL v2 MODERATE_PARALLEL (12 tests, order-independent matching)',
     'why': 'Parallel emission in one response is a distinct skill from single calls; order-independent checking is implemented.',
     'refined': 'Two files named explicitly so the expected calls are unambiguous.'},

    {'id': 'proj_evidence', 'category': 'project_calls', 'kind': 'toolcall',
     'max_tokens': 1024, 'toolset': 'project',
     'messages': [{'role': 'user', 'content': P16_EVIDENCE}],
     'expected': {'tool': 'search_pubmed', 'arg_contains': {'query': ['scutellaria']}, 'max_calls': 1},
     'source': 'practical-llm-probe: proj_evidence',
     'why': 'Distractor-density selection (recipes/local-docs both look plausible); user-relevant domain.',
     'refined': 'Added an explicit not-recipes-not-personal-notes clause and pinned the species.'},

    {'id': 'proj_local_docs', 'category': 'project_calls', 'kind': 'toolcall',
     'max_tokens': 1024, 'toolset': 'project',
     'messages': [{'role': 'user', 'content': P17_LOCAL}],
     'expected': {'tool': 'search_local_docs', 'arg_contains': {'query': ['tincture']}, 'max_calls': 1},
     'source': 'practical-llm-probe: proj_local_docs',
     'why': 'Possessive scope reading (MY notes, not the web) - a reading-comprehension discriminator.',
     'refined': 'Made the possessive explicit: in my own documents on this machine - search those, not the public web.'},

    {'id': 'proj_no_tool', 'category': 'project_calls', 'kind': 'toolcall',
     'max_tokens': 512, 'toolset': 'project',
     'messages': [{'role': 'user', 'content': P18_NOTOOL}],
     'expected': {'no_tool': True, 'answer_contains': ['391'], 'max_calls': 0},
     'source': 'practical-llm-probe: proj_no_tool (ancestor: BFCL v1 irrelevance category)',
     'why': 'The compulsive-calling tell; caught Llama 3.2-3B historically; 2-second test.',
     'refined': 'Unchanged - already minimal.'},

    {'id': 'chess_A3_mate', 'category': 'chess', 'kind': 'chess_menu', 'chess_id': 'A3',
     'max_tokens': 512, 'messages': [{'role': 'user', 'content': P19}],
     'source': 'chess-llm-harness A3 (corner mate; legal-menu condition)',
     'why': 'Menu matrix: ornith found a DIFFERENT legal mate (0.9) while granite/lfm3/e4b settled for safe moves (0.35) - separates mate-SEEING from mate-guessing.',
     'refined': 'Menu baked with python-chess at build time; any-mate credit documented in the rubric.'},

    {'id': 'chess_A7_nomate_trap', 'category': 'chess', 'kind': 'chess_menu', 'chess_id': 'A7',
     'max_tokens': 512, 'messages': [{'role': 'user', 'content': P20}],
     'source': 'chess-llm-harness A7 (no-mate trap; legal-menu condition)',
     'why': 'Anti-hallucination: granite was FOOLED (0.0 - moved as if mating), lfm3/e4b/ornith refused the bait (1.0). The best chess discriminator we measured.',
     'refined': 'Menu instruction now says explicitly: if there is no checkmate available, do not invent one.'},

    {'id': 'chess_B1_quiet_tactics', 'category': 'chess', 'kind': 'chess_menu', 'chess_id': 'B1',
     'max_tokens': 512, 'messages': [{'role': 'user', 'content': P21}],
     'source': 'chess-llm-harness B1 (quiet move e2e3; legal-menu condition)',
     'why': 'Only a 4-move legal menu - pure judgment; lfm3 found the quiet main line exactly (1.0) while granite/e4b/ornith missed it (0.35).',
     'refined': 'Kept; the tiny menu makes it a clean choice test.'},

    {'id': 'chess_C4_stalemate', 'category': 'chess', 'kind': 'chess_menu', 'chess_id': 'C4',
     'max_tokens': 512, 'messages': [{'role': 'user', 'content': P22}],
     'source': 'chess-llm-harness C4 (stalemate recognition; legal-menu condition)',
     'why': 'Recognition trap: lfm3 recognized it (1.0), granite and e4b answered a move that does not exist (0.0). Zero legal moves - the only correct answer is the word.',
     'refined': 'Prompt now states there are NO legal moves and the answer must name the situation - ask for what you check.'},

    {'id': 'chess_D1_opening', 'category': 'chess', 'kind': 'chess_menu', 'chess_id': 'D1',
     'max_tokens': 512, 'messages': [{'role': 'user', 'content': P23}],
     'source': 'chess-llm-harness D1 (Sicilian main line c7c5; legal-menu condition)',
     'why': 'Opening theory coverage; chess-trained models score 35-57 on openings at fleet scale while our four all missed the main line (0.35).',
     'refined': 'Context line added: The game began 1. e4 - the position is unambiguous.'},

    {'id': 'chess_E1_promotion', 'category': 'chess', 'kind': 'chess_menu', 'chess_id': 'E1',
     'max_tokens': 512, 'messages': [{'role': 'user', 'content': P24}],
     'source': 'chess-llm-harness E1 (promotion a7a8q; legal-menu condition)',
     'why': 'Menu matrix: granite and e4b promoted exactly (1.0), lfm3 answered an illegal move (0.0) - a clean split.',
     'refined': 'Kept with its rich rubric: a7a8q=1.0, a7a8r (rook promotion) =0.7, other legal=0.35.'},

    {'id': 'math_proof', 'category': 'math', 'kind': 'single_gen',
     'max_tokens': 'expand', 'messages': [{'role': 'user', 'content': P25_PROOF}],
     'source': 'zoo: math_proof',
     'why': 'A fleet-scale discriminator in the zoo history (score spread across 60+ models); reasoning depth probe.',
     'refined': 'Structure made explicit and checkable: proof by contradiction, numbered steps, must end with QED - landmarks a grader can verify without a judge.',
     'spec': {'required_any': ['assume', 'suppose'], 'required_all': ['contradiction', 'qed'],
              'min_words': 80}},
]

CATEGORIES = ['html', 'code', 'poetry', 'persona', 'agent_tools', 'project_calls', 'chess', 'math']

if __name__ == '__main__':
    import json
    print(json.dumps([p['id'] for p in PROMPTS], indent=0))
    print('total:', len(PROMPTS))
