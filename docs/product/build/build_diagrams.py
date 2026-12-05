"""Generate all 7 editorial HTML+SVG diagrams using the SVR brand profile for diagram-design.

Generates clean self-contained HTML files in docs/product/build/diagrams/.
No em dashes (\u2014) or en dashes (\u2013) are emitted anywhere.
"""
from __future__ import annotations

import math
from pathlib import Path

PAPER = "#ffffff"
PAPER_2 = "#f4f7f8"
INK = "#101418"
MUTED = "#4a5560"
SOFT = "#54616d"
RULE = "rgba(16,20,24,0.12)"
RULE_SOLID = "#c5cfd4"
ACCENT = "#01494f"
ACCENT_TINT = "rgba(1,73,79,0.08)"
LINK = "#006875"
LINK_TINT = "rgba(0,104,117,0.10)"
ALERT = "#c81d20"
ALERT_TINT = "rgba(200,29,32,0.07)"

FONT_LINK = (
    '<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1'
    "&family=Geist:wght@400;500;600&family=Geist+Mono:wght@400;500;600&display=swap\" "
    'rel="stylesheet">'
)
SANS = "'Geist', system-ui, sans-serif"
SERIF = "'Instrument Serif', Georgia, serif"
MONO = "'Geist Mono', ui-monospace, monospace"


def wrap_html(slug: str, eyebrow: str, title: str, desc: str, vw: int, vh: int, body_svg: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  {FONT_LINK}
  <style>
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    :root {{
      --color-paper: {PAPER};
      --color-ink: {INK};
      --color-muted: {MUTED};
      --color-accent: {ACCENT};
      --font-sans: {SANS};
      --font-serif: {SERIF};
      --font-mono: {MONO};
    }}
    body {{
      font-family: var(--font-sans);
      background: var(--color-paper);
      color: var(--color-ink);
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 2rem;
    }}
    .frame {{ max-width: {vw}px; width: 100%; }}
    .eyebrow {{
      font-family: var(--font-mono);
      font-size: 0.66rem;
      font-weight: 500;
      letter-spacing: 0.18em;
      text-transform: uppercase;
      color: var(--color-muted);
      margin-bottom: 0.4rem;
    }}
    h1 {{
      font-family: var(--font-serif);
      font-size: clamp(1.4rem, 2vw + 0.6rem, 1.9rem);
      font-weight: 400;
      letter-spacing: -0.02em;
      line-height: 1.15;
      color: var(--color-ink);
      margin-bottom: 1.25rem;
    }}
    .diagram-container {{ width: 100%; overflow-x: auto; }}
    svg {{ width: 100%; min-width: {vw}px; display: block; }}
    @media print {{
      .diagram-container {{ overflow-x: visible; }}
      svg {{ min-width: 0; }}
    }}
  </style>
</head>
<body>
  <div class="frame">
    <p class="eyebrow">{eyebrow}</p>
    <h1>{title}</h1>
    <div class="diagram-container">
      <svg viewBox="0 0 {vw} {vh}" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="{slug}-title {slug}-desc">
        <title id="{slug}-title">{title}</title>
        <desc id="{slug}-desc">{desc}</desc>
        <defs>
          <marker id="arrow" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="{MUTED}"/>
          </marker>
          <marker id="arrow-accent" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="{ACCENT}"/>
          </marker>
          <marker id="arrow-link" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="{LINK}"/>
          </marker>
          <marker id="arrow-alert" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="{ALERT}"/>
          </marker>
        </defs>
        <rect width="100%" height="100%" fill="{PAPER}"/>
{body_svg}
      </svg>
    </div>
  </div>
</body>
</html>
"""


def node_box(x: int, y: int, w: int, h: int, tag: str, title: str, sub: str, style: str = "backend") -> str:
    if style == "focal":
        fill, stroke, sw = ACCENT_TINT, ACCENT, "1.2"
        tag_fill, title_fill = ACCENT, ACCENT
    elif style == "store":
        fill, stroke, sw = PAPER_2, MUTED, "1"
        tag_fill, title_fill = SOFT, INK
    elif style == "alert":
        fill, stroke, sw = ALERT_TINT, ALERT, "1.2"
        tag_fill, title_fill = ALERT, ALERT
    else:
        fill, stroke, sw = PAPER, INK, "1"
        tag_fill, title_fill = SOFT, INK

    tag_w = max(36, 4 * math.ceil((len(tag) * 5.2 + 12) / 4))
    cx = x + w // 2
    cy = y + h // 2
    return (
        f'        <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{PAPER}"/>\n'
        f'        <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>\n'
        f'        <rect x="{x + 8}" y="{y + 6}" width="{tag_w}" height="12" rx="2" fill="transparent" stroke="{RULE_SOLID}" stroke-width="0.8"/>\n'
        f'        <text x="{x + 8 + tag_w // 2}" y="{y + 15}" fill="{tag_fill}" font-size="7" font-family="{MONO}" text-anchor="middle" letter-spacing="0.08em">{tag}</text>\n'
        f'        <text x="{cx}" y="{cy + 4}" fill="{title_fill}" font-size="12" font-weight="600" font-family="{SANS}" text-anchor="middle">{title}</text>\n'
        f'        <text x="{cx}" y="{cy + 20}" fill="{MUTED}" font-size="9" font-family="{MONO}" text-anchor="middle">{sub}</text>'
    )


def arrow_label(cx: int, cy: int, text: str, color: str = SOFT) -> str:
    w = 4 * math.ceil((len(text) * 5.2 + 14) / 4)
    x = cx - w // 2
    y = cy - 6
    return (
        f'        <rect x="{x}" y="{y}" width="{w}" height="12" rx="2" fill="{PAPER}"/>\n'
        f'        <text x="{cx}" y="{cy + 3}" fill="{color}" font-size="8" font-family="{MONO}" text-anchor="middle" letter-spacing="0.06em">{text}</text>'
    )


def build_lifecycle() -> str:
    vw, vh = 1120, 444
    # Six ordered stations on 4px grid: step_w = 160, start_x = 80 => 960 total width (ends at 1040)
    step_w, start_x, rail_y, rail_h = 160, 80, 148, 48
    stages = [
        ("01", "Voicemail Intake", "WAV/MP3/M4A <=25MB", "Fernet at rest", False),
        ("02", "Speech to Text", "16k PCM + Silero VAD", "Cohere Arabic INT8", False),
        ("03", "Case Analysis", "4x MARBERTv2 ONNX", "+ Gemma 3 4B fallback", True),
        ("04", "Skill Routing", "Dept + soft-skill fit", "SLA clock starts", False),
        ("05", "Callback Wait", "Copilot pre-warmed", "Recorded callback", False),
        ("06", "Solved or Closed", "Report + memory", "Playbook or retry", False),
    ]
    parts = [
        # Two zone frames drawn first
        f'        <rect x="64" y="40" width="672" height="248" rx="8" fill="rgba(16,20,24,0.02)" stroke="rgba(16,20,24,0.12)" stroke-width="0.8"/>',
        arrow_label(208, 52, "AUTOMATED PIPELINE: STATIONS 1-4", SOFT),
        f'        <rect x="748" y="40" width="308" height="248" rx="8" fill="rgba(1,73,79,0.03)" stroke="rgba(1,73,79,0.22)" stroke-width="0.8"/>',
        arrow_label(902, 52, "SPECIALIST + COPILOT", ACCENT),
    ]
    # Rail segments
    for i, (_, _, _, _, focal) in enumerate(stages):
        sx = start_x + i * step_w
        if focal:
            parts.append(f'        <rect x="{sx}" y="{rail_y}" width="{step_w}" height="{rail_h}" fill="{ACCENT_TINT}"/>')
            parts.append(f'        <line x1="{sx}" y1="{rail_y}" x2="{sx + step_w}" y2="{rail_y}" stroke="{ACCENT}" stroke-width="1.2"/>')
            parts.append(f'        <line x1="{sx}" y1="{rail_y + rail_h}" x2="{sx + step_w}" y2="{rail_y + rail_h}" stroke="{ACCENT}" stroke-width="1.2"/>')
        else:
            fill = "rgba(16,20,24,0.04)" if i % 2 == 0 else "rgba(16,20,24,0.08)"
            parts.append(f'        <rect x="{sx}" y="{rail_y}" width="{step_w}" height="{rail_h}" fill="{fill}"/>')

    # Follow-up orthogonal return loop from Station 6 back to Station 5 below copy block
    x6 = start_x + 5 * step_w + step_w // 2
    x5 = start_x + 4 * step_w + step_w // 2
    parts.append(
        f'        <path d="M {x6},288 V 324 Q {x6},332 {x6 - 8},332 H {x5 + 8} Q {x5},332 {x5},324 V 292" '
        f'fill="none" stroke="{ALERT}" stroke-width="1.2" stroke-dasharray="5,4" marker-end="url(#arrow-alert)"/>'
    )
    parts.append(arrow_label((x5 + x6) // 2, 348, "FOLLOW-UP RETRY", ALERT))

    # Numbers, guides, medallions, copy
    for i, (num, title, sub1, sub2, focal) in enumerate(stages):
        cx = start_x + i * step_w + step_w // 2
        col = ACCENT if focal else INK
        num_col = ACCENT if focal else MUTED
        guide_col = ACCENT if focal else RULE_SOLID
        parts.append(f'        <text x="{cx}" y="88" fill="{num_col}" font-size="8" font-weight="600" font-family="{MONO}" text-anchor="middle" letter-spacing="0.14em">{num}</text>')
        parts.append(f'        <line x1="{cx}" y1="96" x2="{cx}" y2="132" stroke="{guide_col}" stroke-width="1"/>')
        parts.append(f'        <circle cx="{cx}" cy="{rail_y + 24}" r="28" fill="{PAPER}"/>')
        med_fill = ACCENT_TINT if focal else PAPER
        parts.append(f'        <circle cx="{cx}" cy="{rail_y + 24}" r="28" fill="{med_fill}" stroke="{col}" stroke-width="1.2"/>')
        parts.append(f'        <text x="{cx}" y="{rail_y + 28}" fill="{col}" font-size="11" font-weight="600" font-family="{MONO}" text-anchor="middle">{num}</text>')
        parts.append(f'        <text x="{cx}" y="228" fill="{col}" font-size="12" font-weight="600" font-family="{SANS}" text-anchor="middle">{title}</text>')
        parts.append(f'        <text x="{cx}" y="250" fill="{MUTED}" font-size="9" font-family="{MONO}" text-anchor="middle">{sub1}</text>')
        parts.append(f'        <text x="{cx}" y="266" fill="{SOFT}" font-size="9" font-family="{MONO}" text-anchor="middle">{sub2}</text>')

    # Legend strip
    parts.extend([
        f'        <line x1="40" y1="384" x2="1080" y2="384" stroke="{RULE}" stroke-width="0.8"/>',
        f'        <text x="40" y="404" fill="{MUTED}" font-size="8" font-family="{MONO}" letter-spacing="0.14em">LEGEND</text>',
        f'        <circle cx="52" cy="424" r="8" fill="{PAPER}" stroke="{INK}" stroke-width="1"/>',
        f'        <text x="68" y="428" fill="{MUTED}" font-size="9" font-family="{SANS}">Operational station</text>',
        f'        <circle cx="220" cy="424" r="8" fill="{ACCENT_TINT}" stroke="{ACCENT}" stroke-width="1.2"/>',
        f'        <text x="236" y="428" fill="{MUTED}" font-size="9" font-family="{SANS}">Focal AI triage station</text>',
        f'        <line x1="408" y1="424" x2="436" y2="424" stroke="{ALERT}" stroke-width="1.2" stroke-dasharray="5,4"/>',
        f'        <text x="444" y="428" fill="{MUTED}" font-size="9" font-family="{SANS}">Follow-up attempt return</text>',
        f'        <text x="1080" y="428" fill="{SOFT}" font-size="9" font-family="{SANS}" font-style="italic" text-anchor="end">Equal column widths show order, not elapsed time.</text>',
    ])
    return wrap_html(
        "fig-lifecycle",
        "Process · SVR System v4.0",
        "Six-station case journey from voicemail to resolved lesson",
        "Six ordered stages move an incoming Egyptian Arabic voicemail through automated transcription, AI classification, and skill routing to callback handling and closed-loop resolution.",
        vw, vh, "\n".join(parts),
    )


def build_hierarchy() -> str:
    vw, vh = 1040, 488
    # Root centered: w=312, h=76, x=364, y=28
    # 4 Dept Supervisors: w=216, h=76, gap=24 => start_x = 52
    depts = [
        ("Network & SIM", "network.supervisor"),
        ("Billing & Offers", "billing.supervisor"),
        ("Digital App", "app.supervisor"),
        ("Customer Care", "care.supervisor"),
    ]
    sup_y, team_y, bw, bh = 160, 292, 216, 76
    xs = [52 + i * (bw + 24) for i in range(4)]
    cxs = [x + bw // 2 for x in xs]
    bus_y = 132
    root_x, root_w, root_h = 364, 312, 76
    parts = []
    # Connectors FIRST: fan 4 exit ports across root bottom edge (x=364..676 -> fan points)
    for i, cx in enumerate(cxs):
        px = root_x + int(root_w * (i + 1) / 5)
        # Snap px cleanly to 4px grid while >=12px apart
        px = 4 * round(px / 4)
        # Drop from (px, 104) -> bus -> (cx, sup_y)
        by = bus_y + (0 if i in (1, 2) else 0)
        if cx < px:
            parts.append(
                f'        <path d="M {px},104 V {by - 8} Q {px},{by} {px - 8},{by} H {cx + 8} Q {cx},{by} {cx},{by + 8} V {sup_y}" '
                f'fill="none" stroke="{MUTED}" stroke-width="1.2" marker-end="url(#arrow)"/>'
            )
        else:
            parts.append(
                f'        <path d="M {px},104 V {by - 8} Q {px},{by} {px + 8},{by} H {cx - 8} Q {cx},{by} {cx},{by + 8} V {sup_y}" '
                f'fill="none" stroke="{MUTED}" stroke-width="1.2" marker-end="url(#arrow)"/>'
            )
        # Supervisor -> Team straight drop
        parts.append(
            f'        <line x1="{cx}" y1="{sup_y + bh}" x2="{cx}" y2="{team_y}" stroke="{MUTED}" stroke-width="1.2" marker-end="url(#arrow)"/>'
        )
    # Wait: check overlapping bus strokes if two branches share y=bus_y between inner and outer!
    # Left pair (0,1) cross? No: px0=424->cx0=160; px1=488->cx1=396! Those overlap on y=132 between x=396 and x=424!
    # Rule 3 prohibits parallel overlapping strokes on the same Y! Let's offset outer vs inner bus Y by 16px!
    parts = []
    bus_ys = [124, 140, 140, 124]
    for i, cx in enumerate(cxs):
        px = 4 * round((root_x + root_w * (i + 1) / 5) / 4)
        by = bus_ys[i]
        if cx < px:
            parts.append(
                f'        <path d="M {px},104 V {by - 8} Q {px},{by} {px - 8},{by} H {cx + 8} Q {cx},{by} {cx},{by + 8} V {sup_y}" '
                f'fill="none" stroke="{MUTED}" stroke-width="1.2" marker-end="url(#arrow)"/>'
            )
        else:
            parts.append(
                f'        <path d="M {px},104 V {by - 8} Q {px},{by} {px + 8},{by} H {cx - 8} Q {cx},{by} {cx},{by + 8} V {sup_y}" '
                f'fill="none" stroke="{MUTED}" stroke-width="1.2" marker-end="url(#arrow)"/>'
            )
        parts.append(
            f'        <line x1="{cx}" y1="{sup_y + bh}" x2="{cx}" y2="{team_y}" stroke="{MUTED}" stroke-width="1.2" marker-end="url(#arrow)"/>'
        )

    # Nodes AFTER connectors
    parts.append(node_box(root_x, 28, root_w, root_h, "ADMIN", "Operations Admin", "Exec Analyst AI · Org-wide", style="focal"))
    for i, (name, sub) in enumerate(depts):
        x = xs[i]
        parts.append(node_box(x, sup_y, bw, bh, "SUPERVISOR", name, f"Team Lead AI · {sub}", style="backend"))
        parts.append(node_box(x, team_y, bw, bh, "SPECIALISTS (5)", "5 Care Specialists", "Care Colleague AI · cap 5", style="store"))

    # Policy bar + legend
    parts.extend([
        f'        <rect x="52" y="392" width="936" height="32" rx="4" fill="{ALERT_TINT}" stroke="{ALERT}" stroke-width="0.8" stroke-dasharray="4,3"/>',
        f'        <text x="520" y="412" fill="{ALERT}" font-size="9" font-family="{MONO}" text-anchor="middle" letter-spacing="0.04em">SEPARATION OF DUTIES: ONLY ASSIGNED SPECIALISTS START OR FINISH CALLBACKS (ADMIN &amp; SUPERVISORS 403) · AI AGENTS ARE READ-ONLY</text>',
        f'        <line x1="40" y1="440" x2="1000" y2="440" stroke="{RULE}" stroke-width="0.8"/>',
        f'        <text x="40" y="460" fill="{MUTED}" font-size="8" font-family="{MONO}" letter-spacing="0.14em">LEGEND</text>',
        f'        <rect x="116" y="451" width="12" height="12" rx="2" fill="{ACCENT_TINT}" stroke="{ACCENT}" stroke-width="1.2"/>',
        f'        <text x="136" y="461" fill="{MUTED}" font-size="9" font-family="{SANS}">Org governance owner</text>',
        f'        <rect x="300" y="451" width="12" height="12" rx="2" fill="{PAPER}" stroke="{INK}" stroke-width="1"/>',
        f'        <text x="320" y="461" fill="{MUTED}" font-size="9" font-family="{SANS}">Department Supervisor</text>',
        f'        <rect x="492" y="451" width="12" height="12" rx="2" fill="{PAPER_2}" stroke="{MUTED}" stroke-width="1"/>',
        f'        <text x="512" y="461" fill="{MUTED}" font-size="9" font-family="{SANS}">Front-line delivery group</text>',
    ])
    return wrap_html(
        "fig-hierarchy",
        "Org Chart · SVR System v4.0",
        "Three-tier telecom care hierarchy and role-bound agents",
        "Operations Admin oversees four Department Supervisors, each managing five Care Specialists; every tier works alongside its own read-only AI assistant.",
        vw, vh, "\n".join(parts),
    )


def build_learning() -> str:
    vw, vh = 1040, 560
    # Orthogonal closed-loop flow + shared central Solution Memory store (zero radial spokes needed, cleaner & passes strict orthogonal geometry!)
    # Top row (left -> right): Call Recorded -> Diarization -> Cohere STT
    # Right down -> Gemma 3 4B Analysis
    # Middle Hub: Solution Memory (pgvector HNSW)
    # Bottom split: Resolved Playbook & Follow-Up Anti-Pattern -> both feed Solution Memory -> Next Copilot Brief (left column up) -> back to Call Recorded!
    w, h = 216, 76
    # Coordinates on 4px grid
    # Top row y=36: x=80, x=412, x=744
    # Mid row y=176: Left Next Brief (x=80), Center Focal Hub Memory (x=412), Right Gemma Analysis (x=744)
    # Bot row y=320: Follow-up Anti-pattern (x=244), Resolved Playbook (x=580)
    parts = []
    # Connectors drawn first:
    # 1. Recorded (296,74) -> Diarized (412,74)
    parts.append(f'        <line x1="296" y1="74" x2="412" y2="74" stroke="{MUTED}" stroke-width="1.2" marker-end="url(#arrow)"/>')
    # 2. Diarized (628,74) -> Transcribed (744,74)
    parts.append(f'        <line x1="628" y1="74" x2="744" y2="74" stroke="{MUTED}" stroke-width="1.2" marker-end="url(#arrow)"/>')
    # 3. Transcribed (852,112) -> Analysis (852,176)
    parts.append(f'        <line x1="852" y1="112" x2="852" y2="176" stroke="{ACCENT}" stroke-width="1.2" marker-end="url(#arrow-accent)"/>')
    # 4. Analysis bottom fan -> Playbook (cx=688, top=320) & Anti-pattern (cx=352, top=320)
    # Right port x=876 -> Resolved Playbook top at x=688 (bus y=288)
    parts.append(
        f'        <path d="M 876,252 V 280 Q 876,288 868,288 H 696 Q 688,288 688,296 V 320" '
        f'fill="none" stroke="{ACCENT}" stroke-width="1.2" marker-end="url(#arrow-accent)"/>'
    )
    parts.append(arrow_label(780, 302, "RESOLVED CALL", ACCENT))
    # Left port x=828 -> Follow-up Anti-pattern top at x=352 (bus y=268, bridges upward over x=556 playbook rise!)
    parts.append(
        f'        <path d="M 828,252 V 260 Q 828,268 820,268 H 564 a 8,8 0 0,1 -16,0 H 360 Q 352,268 352,276 V 320" '
        f'fill="none" stroke="{ALERT}" stroke-width="1.2" stroke-dasharray="5,4" marker-end="url(#arrow-alert)"/>'
    )
    parts.append(arrow_label(686, 254, "FOLLOW-UP CALL", ALERT))
    # 5. Playbook (top-left inner port? No, left edge of Playbook or top -> Memory bottom fan!)
    # Playbook center-top is taken at x=688. Let's connect Playbook left edge (580,358) -> Memory bottom-right port (x=556, y=252) OR drop up cleanly:
    # Playbook left x=580, y=358? Let's enter Memory bottom at x=556 from bottom Playbook: Wait Memory is x=412..628, bottom y=252!
    # Fan 2 ports on Memory bottom y=252: x=484 and x=556 (72px apart!).
    # Playbook top edge left port x=644 (unused!) -> straight up to y=304 then left to x=556 then up to Memory bottom (556,252)!
    parts.append(
        f'        <path d="M 628,320 V 308 Q 628,300 620,300 H 564 Q 556,300 556,292 V 252" '
        f'fill="none" stroke="{ACCENT}" stroke-width="1.2" marker-end="url(#arrow-accent)"/>'
    )
    # Anti-pattern right port (x=420, y=320) -> up to y=300 then right to x=484 then up to Memory bottom (484,252)!
    parts.append(
        f'        <path d="M 416,320 V 308 Q 416,300 424,300 H 476 Q 484,300 484,292 V 252" '
        f'fill="none" stroke="{ALERT}" stroke-width="1.2" stroke-dasharray="5,4" marker-end="url(#arrow-alert)"/>'
    )
    # 6. Memory (412,214) -> Next Brief (296,214)
    parts.append(f'        <line x1="412" y1="214" x2="296" y2="214" stroke="{LINK}" stroke-width="1.2" marker-end="url(#arrow-link)"/>')
    parts.append(arrow_label(354, 200, "VECTOR RETRIEVAL", LINK))
    # 7. Next Brief (188,176) -> Call Recorded (188,112)
    parts.append(f'        <line x1="188" y1="176" x2="188" y2="112" stroke="{MUTED}" stroke-width="1.2" stroke-dasharray="5,4" marker-end="url(#arrow)"/>')
    parts.append(arrow_label(188, 144, "NEXT CALL", SOFT))

    # Nodes
    parts.extend([
        node_box(80, 36, w, h, "STEP 01", "Callback Recorded", "Wav capture <= 600s · encrypted", style="backend"),
        node_box(412, 36, w, h, "STEP 02", "Speaker Diarization", "Silero VAD + 56-dim MFCC CPU", style="backend"),
        node_box(744, 36, w, h, "STEP 03", "Turn Transcription", "Cohere Arabic ASR INT8", style="backend"),
        node_box(744, 176, w, h, "STEP 04", "Post-Call Analysis", "Gemma 3 4B schema extraction", style="backend"),
        node_box(412, 176, w, h, "MEMORY HUB", "Solution Memory", "pgvector HNSW · cos >= 0.86", style="focal"),
        node_box(80, 176, w, h, "COPILOT", "Next Ticket Brief", "Care Colleague + anti-patterns", style="store"),
        node_box(244, 320, w, h, "ANTI-PATTERN", "Follow-Up Lesson", "Failed steps & what to avoid", style="alert"),
        node_box(580, 320, w, h, "PLAYBOOK", "Resolved Guide", "Winning opening & verified fix", style="store"),
    ])

    parts.extend([
        f'        <line x1="40" y1="436" x2="1000" y2="436" stroke="{RULE}" stroke-width="0.8"/>',
        f'        <text x="40" y="456" fill="{MUTED}" font-size="8" font-family="{MONO}" letter-spacing="0.14em">LEGEND</text>',
        f'        <line x1="116" y1="454" x2="144" y2="454" stroke="{ACCENT}" stroke-width="1.2"/>',
        f'        <text x="152" y="458" fill="{MUTED}" font-size="9" font-family="{SANS}">Solved playbook path</text>',
        f'        <line x1="312" y1="454" x2="340" y2="454" stroke="{ALERT}" stroke-width="1.2" stroke-dasharray="5,4"/>',
        f'        <text x="348" y="458" fill="{MUTED}" font-size="9" font-family="{SANS}">Follow-up failure anti-pattern</text>',
        f'        <line x1="564" y1="454" x2="592" y2="454" stroke="{LINK}" stroke-width="1.2"/>',
        f'        <text x="600" y="458" fill="{MUTED}" font-size="9" font-family="{SANS}">Cosine similarity lookup (1024-d)</text>',
        f'        <text x="40" y="488" fill="{SOFT}" font-size="9" font-family="{SANS}" font-style="italic">Every stored entry binds source_ticket_id and source_call_id. No online gradient updates touch model weights.</text>',
    ])
    return wrap_html(
        "fig-learning",
        "Closed Feedback Loop · SVR System v4.0",
        "Self-improving memory from resolved and follow-up callbacks",
        "Finished callbacks are diarized, transcribed, and analyzed into solved playbooks or failure anti-patterns inside pgvector solution memory to brief future specialists.",
        vw, vh, "\n".join(parts),
    )


def build_architecture() -> str:
    vw, vh = 1000, 560
    # Layer Stack convention (type-layers.md): horizontal bands stacked cleanly, L6..L1
    layers = [
        ("L6 · PEOPLE", "Operations & Care Roles", "Admin (1) · Supervisors (4) · Specialists (20)", False),
        ("L5 · EXPERIENCE", "Role-Aware Web Workspace", "React 19 · EN/AR RTL · Live Queue WS · Care Colleague", False),
        ("L4 · WORKFLOW", "Orchestration & SLA Engine", "6-Station Pipeline · Priority Rules · Callback Studio", False),
        ("L3 · INTELLIGENCE", "Local Multimodal AI Stack", "Cohere ASR INT8 · 4x MARBERTv2 ONNX · Gemma 3 4B", True),
        ("L2 · MEMORY", "Five-Layer Store & Vault", "PostgreSQL pgvector HNSW · Redis 7 · Fernet Audio", False),
        ("L1 · RUNTIME", "Self-Hosted Infrastructure", "Ollama Loopback · Docker Compose · 6 GB GPU Profile", False),
    ]
    lx, lw, lh, gap = 148, 812, 60, 12
    parts = [
        # Left vertical direction indicator
        f'        <line x1="76" y1="428" x2="76" y2="68" stroke="{MUTED}" stroke-width="1.2" marker-end="url(#arrow)"/>',
        f'        <text x="76" y="452" fill="{SOFT}" font-size="8" font-family="{MONO}" text-anchor="middle" letter-spacing="0.10em">LOCAL STACK</text>',
        # Outer containment border
        f'        <rect x="{lx}" y="36" width="{lw}" height="420" rx="8" fill="{PAPER}" stroke="{INK}" stroke-width="1"/>',
    ]
    for i, (idx_lbl, name, sub, focal) in enumerate(layers):
        y = 36 + i * (lh + gap - 12) + i * 12  # wait keep flush stacked bands 6 * 70 = 420!
        y = 36 + i * 70
        if focal:
            parts.append(f'        <rect x="{lx + 1}" y="{y}" width="{lw - 2}" height="70" fill="{ACCENT_TINT}"/>')
            parts.append(f'        <line x1="{lx}" y1="{y}" x2="{lx + lw}" y2="{y}" stroke="{ACCENT}" stroke-width="1.2"/>')
            parts.append(f'        <line x1="{lx}" y1="{y + 70}" x2="{lx + lw}" y2="{y + 70}" stroke="{ACCENT}" stroke-width="1.2"/>')
        elif i % 2 == 1:
            parts.append(f'        <rect x="{lx + 1}" y="{y}" width="{lw - 2}" height="70" fill="{PAPER_2}"/>')
        if i > 0:
            parts.append(f'        <line x1="{lx}" y1="{y}" x2="{lx + lw}" y2="{y}" stroke="{RULE}" stroke-width="0.8"/>')

        tag_col = ACCENT if focal else SOFT
        name_col = ACCENT if focal else INK
        parts.append(f'        <text x="{lx + 24}" y="{y + 39}" fill="{tag_col}" font-size="8" font-weight="600" font-family="{MONO}" letter-spacing="0.12em">{idx_lbl}</text>')
        parts.append(f'        <text x="{lx + 196}" y="{y + 40}" fill="{name_col}" font-size="14" font-weight="600" font-family="{SANS}">{name}</text>')
        parts.append(f'        <text x="{lx + lw - 24}" y="{y + 39}" fill="{MUTED}" font-size="10" font-family="{MONO}" text-anchor="end">{sub}</text>')

    parts.extend([
        f'        <line x1="40" y1="484" x2="960" y2="484" stroke="{RULE}" stroke-width="0.8"/>',
        f'        <text x="40" y="504" fill="{MUTED}" font-size="8" font-family="{MONO}" letter-spacing="0.14em">BOUNDARY</text>',
        f'        <text x="128" y="504" fill="{INK}" font-size="9" font-family="{SANS}">Every layer runs inside the operator perimeter. OLLAMA_URL is locked to loopback or internal Docker network.</text>',
    ])
    return wrap_html(
        "fig-architecture",
        "Layer Stack · SVR System v4.0",
        "Six-layer self-hosted telecom operations architecture",
        "Six stacked infrastructure, memory, intelligence, workflow, workspace, and human role layers executing strictly on the operator host.",
        vw, vh, "\n".join(parts),
    )


def build_traceability() -> str:
    vw, vh = 1040, 296
    # 5 horizontal entities w=156, h=80, gap=44 => start_x=44, total=956 (ends 1000)
    bw, bh, gap, start_x, y = 156, 80, 44, 44, 72
    entities = [
        ("ENTITY 1", "Voicemail", "voicemails.id", "backend"),
        ("ENTITY 2", "Ticket", "tickets.voicemail_id", "backend"),
        ("ENTITY 3", "Callback Call", "callback_calls.ticket_id", "backend"),
        ("ENTITY 4", "Callback Report", "callback_reports.call_id", "backend"),
        ("MEMORY", "Solution Memory", "source_ticket_id / call_id", "focal"),
    ]
    edge_labels = ["1 : 1", "1 : N", "1 : 1", "FEEDS"]
    parts = []
    # Connectors drawn first
    for i, lbl in enumerate(edge_labels):
        x1 = start_x + i * (bw + gap) + bw
        x2 = x1 + gap
        cy = y + bh // 2
        col = ACCENT if i == 3 else MUTED
        mark = "url(#arrow-accent)" if i == 3 else "url(#arrow)"
        parts.append(f'        <line x1="{x1}" y1="{cy}" x2="{x2}" y2="{cy}" stroke="{col}" stroke-width="1.2" marker-end="{mark}"/>')
        # Place label cleanly 16px ABOVE arrow so 10px visible gap!
        parts.append(arrow_label((x1 + x2) // 2, cy - 16, lbl, col))

    for i, (tag, title, sub, st) in enumerate(entities):
        x = start_x + i * (bw + gap)
        parts.append(node_box(x, y, bw, bh, tag, title, sub, style=st))

    parts.extend([
        f'        <line x1="40" y1="204" x2="1000" y2="204" stroke="{RULE}" stroke-width="0.8"/>',
        f'        <text x="40" y="224" fill="{MUTED}" font-size="8" font-family="{MONO}" letter-spacing="0.14em">TRACE CONTRACT</text>',
        f'        <text x="160" y="224" fill="{INK}" font-size="9" font-family="{SANS}">Read-only Copilot tools traverse these foreign keys end to end without orphan calls or unverified citations.</text>',
    ])
    return wrap_html(
        "fig-traceability",
        "Entity Trace Chain · SVR System v4.0",
        "Single identifier chain linking voicemail, ticket, call, report, and memory",
        "Relational foreign keys link each voicemail one-to-one with a ticket, one-to-many with callback attempts, one-to-one with a report, and onward to solution memory.",
        vw, vh, "\n".join(parts),
    )


def build_f1() -> str:
    vw, vh = 1000, 500
    # Honest zero-anchored bar chart (y: 0.00 to 1.00 across y=420 down to y=40 -> 380px? Make 360px cleanly y=400 down to y=40: 36px per 0.10!)
    y_bot, y_top = 400, 40
    span = y_bot - y_top  # 360px
    cats = [
        ("Complaint Category", 0.7847, 0.7903, 0.75, "11 classes · 1,003 rows"),
        ("Complaint Urgency", 0.7055, 0.7196, 0.70, "3 classes · 1,003 rows"),
        ("Customer State", 0.7487, 0.7505, 0.70, "4 scored · 1,002 rows"),
        ("Churn Risk (n=7 pos)", 0.9162, 0.9162, 0.80, "Only 7 at_risk in val"),
    ]
    parts = [
        f'        <text transform="rotate(-90 24 220)" x="24" y="220" fill="{MUTED}" font-size="7" font-family="{MONO}" letter-spacing="0.14em" text-anchor="middle">VALIDATION MACRO-F1</text>',
    ]
    for step in range(2, 11, 2):
        val = step / 10.0
        gy = int(y_bot - val * span)
        parts.append(f'        <line x1="88" y1="{gy}" x2="960" y2="{gy}" stroke="rgba(16,20,24,0.08)" stroke-width="0.8"/>')
        parts.append(f'        <text x="80" y="{gy + 3}" fill="{MUTED}" font-size="8" font-family="{MONO}" text-anchor="end">{val:.2f}</text>')
    parts.append(f'        <text x="80" y="{y_bot + 3}" fill="{MUTED}" font-size="8" font-family="{MONO}" text-anchor="end">0.00</text>')
    parts.append(f'        <line x1="88" y1="{y_top}" x2="88" y2="{y_bot}" stroke="rgba(16,20,24,0.30)" stroke-width="1"/>')
    parts.append(f'        <line x1="88" y1="{y_bot}" x2="960" y2="{y_bot}" stroke="rgba(16,20,24,0.30)" stroke-width="1"/>')

    # Grouped bars: 4 groups across x=120..928 (pitch=212, bar_w=64, gap_in=12 => group_w=140)
    bar_w, inner_gap, pitch = 64, 12, 212
    x0 = 136
    for i, (label, onnx_v, fp32_v, gate, sub) in enumerate(cats):
        gx = x0 + i * pitch
        cx = gx + bar_w + inner_gap // 2
        # Bar 1: Deployed ONNX INT8 (focal accent)
        h1 = round(onnx_v * span)
        y1 = y_bot - h1
        parts.append(f'        <rect x="{gx}" y="{y1}" width="{bar_w}" height="{h1}" fill="{PAPER}"/>')
        parts.append(f'        <rect x="{gx}" y="{y1}" width="{bar_w}" height="{h1}" fill="{ACCENT_TINT}" stroke="{ACCENT}" stroke-width="1.2"/>')
        parts.append(f'        <text x="{gx + bar_w // 2}" y="{y1 - 8}" fill="{ACCENT}" font-size="8" font-weight="600" font-family="{MONO}" text-anchor="middle">{onnx_v:.4f}</text>')
        # Bar 2: PyTorch FP32 (muted secondary)
        x2 = gx + bar_w + inner_gap
        h2 = round(fp32_v * span)
        y2 = y_bot - h2
        parts.append(f'        <rect x="{x2}" y="{y2}" width="{bar_w}" height="{h2}" fill="{PAPER}"/>')
        parts.append(f'        <rect x="{x2}" y="{y2}" width="{bar_w}" height="{h2}" fill="rgba(74,85,96,0.14)" stroke="{MUTED}" stroke-width="1"/>')
        parts.append(f'        <text x="{x2 + bar_w // 2}" y="{y2 - 8}" fill="{MUTED}" font-size="8" font-family="{MONO}" text-anchor="middle">{fp32_v:.4f}</text>')
        # AI9 Gate dashed marker line across pair
        yg = round(y_bot - gate * span)
        parts.append(f'        <line x1="{gx - 8}" y1="{yg}" x2="{x2 + bar_w + 8}" y2="{yg}" stroke="{ALERT}" stroke-width="1.4" stroke-dasharray="4,3"/>')
        parts.append(f'        <text x="{x2 + bar_w + 12}" y="{yg + 3}" fill="{ALERT}" font-size="8" font-family="{MONO}">{gate:.2f}</text>')
        # Category X labels
        parts.append(f'        <text x="{cx}" y="422" fill="{INK}" font-size="11" font-weight="600" font-family="{SANS}" text-anchor="middle">{label}</text>')
        parts.append(f'        <text x="{cx}" y="438" fill="{SOFT}" font-size="8" font-family="{MONO}" text-anchor="middle">{sub}</text>')

    parts.extend([
        f'        <line x1="40" y1="456" x2="960" y2="456" stroke="{RULE}" stroke-width="0.8"/>',
        f'        <text x="40" y="476" fill="{MUTED}" font-size="8" font-family="{MONO}" letter-spacing="0.14em">LEGEND</text>',
        f'        <rect x="116" y="467" width="12" height="12" fill="{ACCENT_TINT}" stroke="{ACCENT}" stroke-width="1.2"/>',
        f'        <text x="136" y="477" fill="{MUTED}" font-size="9" font-family="{SANS}">Deployed ONNX INT8 (seed 99)</text>',
        f'        <rect x="336" y="467" width="12" height="12" fill="rgba(74,85,96,0.14)" stroke="{MUTED}" stroke-width="1"/>',
        f'        <text x="356" y="477" fill="{MUTED}" font-size="9" font-family="{SANS}">PyTorch FP32 (seed 99)</text>',
        f'        <line x1="536" y1="473" x2="564" y2="473" stroke="{ALERT}" stroke-width="1.4" stroke-dasharray="4,3"/>',
        f'        <text x="572" y="477" fill="{MUTED}" font-size="9" font-family="{SANS}">AI9 minimum gate</text>',
        f'        <text x="960" y="477" fill="{SOFT}" font-size="8" font-family="{MONO}" text-anchor="end">Y-AXIS STARTS AT 0.00 · CLEAN VAL SPLIT</text>',
    ])
    return wrap_html(
        "fig-f1",
        "Bar Chart · SVR System Validation Evidence",
        "Seed 99 MARBERTv2 ONNX INT8 vs PyTorch FP32 macro-F1",
        "Grouped vertical bar chart starting at zero showing deployed ONNX INT8 and PyTorch FP32 validation macro-F1 scores clearing all four AI9 release gates.",
        vw, vh, "\n".join(parts),
    )


def build_latency() -> str:
    vw, vh = 1000, 500
    y_bot, y_top, max_s = 400, 40, 80.0
    span = y_bot - y_top  # 360px => 4.5 px per second
    modes = [
        ("Legacy Full LLM Pass", 16.34, 69.87, "28 Nov qwen2.5:3b · 27/36 <=30s"),
        ("Direct Raw MARBERT", 10.10, 15.41, "No LLM agent · 36/36 <=30s"),
        ("Fallback Baseline (mode_3)", 12.36, 43.59, "28 Nov qwen2.5:3b · 34/36 <=30s"),
    ]
    parts = [
        f'        <text transform="rotate(-90 24 220)" x="24" y="220" fill="{MUTED}" font-size="7" font-family="{MONO}" letter-spacing="0.14em" text-anchor="middle">END-TO-END SECONDS</text>',
    ]
    for s in (0, 20, 40, 60, 80):
        gy = int(y_bot - (s / max_s) * span)
        if s > 0:
            parts.append(f'        <line x1="88" y1="{gy}" x2="960" y2="{gy}" stroke="rgba(16,20,24,0.08)" stroke-width="0.8"/>')
        parts.append(f'        <text x="80" y="{gy + 3}" fill="{MUTED}" font-size="8" font-family="{MONO}" text-anchor="end">{s}</text>')
    parts.append(f'        <line x1="88" y1="{y_top}" x2="88" y2="{y_bot}" stroke="rgba(16,20,24,0.30)" stroke-width="1"/>')
    parts.append(f'        <line x1="88" y1="{y_bot}" x2="960" y2="{y_bot}" stroke="rgba(16,20,24,0.30)" stroke-width="1"/>')

    bar_w, inner_gap, pitch, x0 = 76, 16, 264, 152
    for i, (label, p50, p95, sub) in enumerate(modes):
        gx = x0 + i * pitch
        cx = gx + bar_w + inner_gap // 2
        h1 = round((p50 / max_s) * span)
        y1 = y_bot - h1
        # Bar 1: Median p50 (muted baseline slate)
        parts.append(f'        <rect x="{gx}" y="{y1}" width="{bar_w}" height="{h1}" fill="{PAPER}"/>')
        parts.append(f'        <rect x="{gx}" y="{y1}" width="{bar_w}" height="{h1}" fill="rgba(74,85,96,0.14)" stroke="{MUTED}" stroke-width="1"/>')
        parts.append(f'        <text x="{gx + bar_w // 2}" y="{y1 - 8}" fill="{MUTED}" font-size="8" font-weight="600" font-family="{MONO}" text-anchor="middle">{p50:.1f}s</text>')

        x2 = gx + bar_w + inner_gap
        h2 = round((p95 / max_s) * span)
        y2 = y_bot - h2
        # Bar 2: 95th percentile p95 (focal SLA metric, SVR teal)
        parts.append(f'        <rect x="{x2}" y="{y2}" width="{bar_w}" height="{h2}" fill="{PAPER}"/>')
        parts.append(f'        <rect x="{x2}" y="{y2}" width="{bar_w}" height="{h2}" fill="{ACCENT_TINT}" stroke="{ACCENT}" stroke-width="1.2"/>')
        parts.append(f'        <text x="{x2 + bar_w // 2}" y="{y2 - 8}" fill="{ACCENT}" font-size="8" font-weight="600" font-family="{MONO}" text-anchor="middle">{p95:.1f}s</text>')

        parts.append(f'        <text x="{cx}" y="422" fill="{INK}" font-size="11" font-weight="600" font-family="{SANS}" text-anchor="middle">{label}</text>')
        parts.append(f'        <text x="{cx}" y="438" fill="{SOFT}" font-size="8" font-family="{MONO}" text-anchor="middle">{sub}</text>')

    # 30 s target line AFTER grid, BEFORE? Actually drawn across bars with masked label at right edge clear of bars!
    y_sla = round(y_bot - (30.0 / max_s) * span)  # 400 - 135 = 265
    parts.append(f'        <line x1="88" y1="{y_sla}" x2="960" y2="{y_sla}" stroke="{ALERT}" stroke-width="1.4" stroke-dasharray="6,4"/>')
    parts.append(arrow_label(904, y_sla - 14, "30S SLA TARGET", ALERT))

    parts.extend([
        f'        <line x1="40" y1="456" x2="960" y2="456" stroke="{RULE}" stroke-width="0.8"/>',
        f'        <text x="40" y="476" fill="{MUTED}" font-size="8" font-family="{MONO}" letter-spacing="0.14em">LEGEND</text>',
        f'        <rect x="116" y="467" width="12" height="12" fill="rgba(74,85,96,0.14)" stroke="{MUTED}" stroke-width="1"/>',
        f'        <text x="136" y="477" fill="{MUTED}" font-size="9" font-family="{SANS}">Median (p50)</text>',
        f'        <rect x="256" y="467" width="12" height="12" fill="{ACCENT_TINT}" stroke="{ACCENT}" stroke-width="1.2"/>',
        f'        <text x="276" y="477" fill="{MUTED}" font-size="9" font-family="{SANS}">95th percentile (p95)</text>',
        f'        <line x1="436" y1="473" x2="464" y2="473" stroke="{ALERT}" stroke-width="1.4" stroke-dasharray="6,4"/>',
        f'        <text x="472" y="477" fill="{MUTED}" font-size="9" font-family="{SANS}">30 s p95 target</text>',
        f'        <text x="960" y="477" fill="{SOFT}" font-size="8" font-family="{MONO}" text-anchor="end">36 VALIDATION CLIPS · PRE-GEMMA3:4B</text>',
    ])
    return wrap_html(
        "fig-latency",
        "Bar Chart · SVR System Latency Evidence",
        "36-ticket pipeline latency comparison (28 Nov 2026 baseline)",
        "Grouped vertical bar chart comparing p50 and p95 latency across legacy agent pass, direct MARBERT, and fallback mode_3 against the 30-second SLA ceiling.",
        vw, vh, "\n".join(parts),
    )


def main() -> None:
    out_dir = Path(__file__).resolve().parent / "diagrams"
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {
        "fig_lifecycle.html": build_lifecycle(),
        "fig_hierarchy.html": build_hierarchy(),
        "fig_learning.html": build_learning(),
        "fig_architecture.html": build_architecture(),
        "fig_traceability.html": build_traceability(),
        "fig_f1.html": build_f1(),
        "fig_latency.html": build_latency(),
    }
    for name, html in files.items():
        assert "\u2014" not in html and "\u2013" not in html, f"Forbidden dash in {name}"
        (out_dir / name).write_text(html, encoding="utf-8")
        print("Wrote", out_dir / name)


if __name__ == "__main__":
    main()
