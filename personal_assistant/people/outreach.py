"""Draft outreach messages — LinkedIn connection notes and cold emails.

Two modes:
  - "application"  — follows up on a specific posting the candidate applied to.
  - "speculative"  — proactive interest in a company with no (known) posting,
                     anchored on the candidate's domain fit.

Pure text generation: no sending, no persistence. The digest carries the drafts.
"""

import logging

import anthropic

from personal_assistant.config import settings

logger = logging.getLogger(__name__)

client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

_HIGHLIGHTS_EN = (
    "Lead Software Developer at a medical device startup (Flutter, Python, Azure, Kubernetes); "
    "Full Stack Developer with Vue.js and Django; B.Eng. Software Engineering, Polytechnique Montréal"
)
_HIGHLIGHTS_FR = (
    "Développeur Logiciel Principal dans une startup de dispositifs médicaux (Flutter, Python, Azure, Kubernetes) ; "
    "Développeur Full Stack avec Vue.js et Django ; B.Ing. Génie logiciel, Polytechnique Montréal"
)

# ── Application mode (there is a specific posting) ────────────────────────────────

CONNECTION_NOTE_EN = """\
Write a short LinkedIn connection request note (max 280 characters).

Context: A developer applied for {job_title} at {company} and is reaching out to {contact_name} ({contact_title}).
Relevant background: {highlights}

Rules:
1. Start with "Hi {contact_name}," — always use their first name.
2. One sentence stating interest in the role by name.
3. One sentence summarizing relevant background (brief, factual — no buzzwords).
4. One sentence asking for a quick chat with them or someone on the team.
5. End with just "Thanks" on its own line.
6. Professional but natural — not a cover letter, not a tweet.
7. NEVER use the — character. If you need a pause, use a comma or write two sentences.
8. Under 280 characters total.
9. Never say "engineer" — say "developer" if needed.

Return ONLY the note text.
"""

CONNECTION_NOTE_FR = """\
Rédige une courte note de demande de connexion LinkedIn (280 caractères max).

Contexte : Un développeur a postulé pour {job_title} chez {company} et contacte {contact_name} ({contact_title}).
Parcours pertinent : {highlights}

Règles :
1. Commencer par "Bonjour {contact_name}," — toujours utiliser le prénom.
2. Une phrase exprimant l'intérêt pour le poste en le nommant.
3. Une phrase résumant le parcours pertinent (factuel, pas de jargon marketing).
4. Une phrase demandant une discussion rapide avec eux ou quelqu'un dans l'équipe.
5. Terminer par "Merci" seul sur sa ligne.
6. Professionnel mais naturel — pas une lettre de motivation.
7. Ne JAMAIS utiliser le caractère —. Utiliser une virgule ou deux phrases à la place.
8. 280 caractères maximum au total.
9. Ne jamais dire «ingénieur» — dire «développeur».

Retourne UNIQUEMENT le texte de la note.
"""

COLD_EMAIL_EN = """\
Write a short cold outreach email to a contact at a company the candidate applied to.

Candidate: Gabriel Touchette  |  Role: {job_title} at {company}
Contact: {contact_name}, {contact_title}
Background: {highlights}

Rules:
1. Subject line on first line: "{job_title} Application" — nothing else, no candidate name, no "Quick Note".
2. Salutation: "Dear {contact_name}," — never "Hi".
3. Paragraph 1: State that you recently applied for the role and are following up directly. One sentence.
4. Paragraph 2: 2-3 sentences on relevant background and skills — factual, no hype. Do NOT include a sentence about why the company's work is interesting or what draws you to them. Stay focused on what you bring.
5. Paragraph 3: Ask for a quick call. Add a polite line in case this is the wrong inbox.
6. No buzzwords, no superlatives. Active voice, plain sentences.
7. If you feel like using — to join two clauses, write them as two separate sentences instead. NEVER use the — character.
8. Never say "engineer" — say "developer".
9. Signature block (exactly):
   Best,
   Gabriel Touchette
   438-787-1795
   https://www.linkedin.com/in/gabriel-r-touchette/

Return subject line + body only.
"""

COLD_EMAIL_FR = """\
Rédige un courriel de prospection court pour un contact dans une entreprise où le candidat a postulé.

Candidat : Gabriel Touchette  |  Poste : {job_title} chez {company}
Contact : {contact_name}, {contact_title}
Parcours : {highlights}

Règles :
1. Ligne d'objet en première ligne : «Candidature — {job_title}» — rien d'autre.
2. Formule d'appel : «Bonjour {contact_name},» — jamais «Salut».
3. Paragraphe 1 : Indiquer qu'on a récemment postulé et qu'on fait un suivi direct. Une seule phrase.
4. Paragraphe 2 : 2-3 phrases sur le parcours et les compétences pertinentes — factuel, sans exagération. Ne PAS inclure de phrase sur pourquoi l'entreprise est intéressante. Se concentrer sur ce que l'on apporte.
5. Paragraphe 3 : Demander un appel rapide. Ajouter une ligne polie au cas où ce n'est pas la bonne boîte mail.
6. Voix active, phrases simples, pas de jargon.
7. Ne JAMAIS utiliser le caractère —. Utiliser un point ou une virgule à la place.
8. Ne jamais dire «ingénieur» — dire «développeur».
9. Signature (exactement) :
   Cordialement,
   Gabriel Touchette
   438-787-1795
   https://www.linkedin.com/in/gabriel-r-touchette/

Retourne uniquement l'objet et le corps du message.
"""

# ── Speculative mode (no posting — proactive interest) ───────────────────────────

SPECULATIVE_NOTE_EN = """\
Write a short LinkedIn connection request note (max 280 characters).

Context: A developer is proactively reaching out to {contact_name} ({contact_title}) at {company} \
because the company's work is a strong fit for their background. There is no specific job posting.
Why this candidate fits {company}: {why_fit}
Relevant background: {highlights}

Rules:
1. Start with "Hi {contact_name}," — always use their first name.
2. One sentence on genuine interest in {company} and its domain (specific, not generic flattery).
3. One sentence summarizing the directly-relevant background (brief, factual).
4. One sentence asking to connect / for a quick chat about any current or upcoming needs.
5. End with just "Thanks" on its own line.
6. Professional but natural — not a cover letter, not a tweet.
7. NEVER use the — character. Use a comma or two sentences.
8. Under 280 characters total.
9. Never say "engineer" — say "developer" if needed.

Return ONLY the note text.
"""

SPECULATIVE_NOTE_FR = """\
Rédige une courte note de demande de connexion LinkedIn (280 caractères max).

Contexte : Un développeur contacte proactivement {contact_name} ({contact_title}) chez {company} \
parce que le travail de l'entreprise correspond fortement à son profil. Il n'y a pas d'offre précise.
Pourquoi ce candidat correspond à {company} : {why_fit}
Parcours pertinent : {highlights}

Règles :
1. Commencer par "Bonjour {contact_name}," — toujours le prénom.
2. Une phrase d'intérêt sincère pour {company} et son domaine (précise, pas de flatterie générique).
3. Une phrase résumant le parcours directement pertinent (factuel).
4. Une phrase proposant de se connecter / discuter des besoins actuels ou à venir.
5. Terminer par "Merci" seul sur sa ligne.
6. Professionnel mais naturel.
7. Ne JAMAIS utiliser le caractère —. Utiliser une virgule ou deux phrases.
8. 280 caractères maximum.
9. Ne jamais dire «ingénieur» — dire «développeur».

Retourne UNIQUEMENT le texte de la note.
"""

SPECULATIVE_EMAIL_EN = """\
Write a short, proactive cold email to a contact at a company the candidate admires (no job posting exists).

Candidate: Gabriel Touchette  |  Target role: {job_title} at {company}
Contact: {contact_name}, {contact_title}
Why this candidate fits {company}: {why_fit}
Background: {highlights}

Rules:
1. Subject line on first line: "Developer interested in {company}" — nothing else.
2. Salutation: "Dear {contact_name},".
3. Paragraph 1: One sentence of specific, genuine interest in {company} and its domain.
4. Paragraph 2: 2-3 sentences on directly-relevant background and skills — factual, no hype.
5. Paragraph 3: Ask whether they have (or expect) a need for someone with this background, and offer a quick call. Add a polite line in case this is the wrong inbox.
6. No buzzwords, no superlatives. Active voice, plain sentences.
7. NEVER use the — character. Write two sentences instead.
8. Never say "engineer" — say "developer".
9. Signature block (exactly):
   Best,
   Gabriel Touchette
   438-787-1795
   https://www.linkedin.com/in/gabriel-r-touchette/

Return subject line + body only.
"""

SPECULATIVE_EMAIL_FR = """\
Rédige un courriel de prospection proactif pour un contact dans une entreprise admirée (aucune offre existante).

Candidat : Gabriel Touchette  |  Poste visé : {job_title} chez {company}
Contact : {contact_name}, {contact_title}
Pourquoi ce candidat correspond à {company} : {why_fit}
Parcours : {highlights}

Règles :
1. Ligne d'objet en première ligne : «Développeur intéressé par {company}» — rien d'autre.
2. Formule d'appel : «Bonjour {contact_name},».
3. Paragraphe 1 : Une phrase d'intérêt précis et sincère pour {company} et son domaine.
4. Paragraphe 2 : 2-3 phrases sur le parcours et les compétences directement pertinents — factuel.
5. Paragraphe 3 : Demander s'ils ont (ou prévoient) un besoin pour ce profil, et proposer un appel rapide. Ajouter une ligne polie au cas où ce n'est pas la bonne boîte mail.
6. Voix active, phrases simples, pas de jargon.
7. Ne JAMAIS utiliser le caractère —. Écrire deux phrases.
8. Ne jamais dire «ingénieur» — dire «développeur».
9. Signature (exactement) :
   Cordialement,
   Gabriel Touchette
   438-787-1795
   https://www.linkedin.com/in/gabriel-r-touchette/

Retourne uniquement l'objet et le corps du message.
"""

_TEMPLATES = {
    ("application", "linkedin", "en"): CONNECTION_NOTE_EN,
    ("application", "linkedin", "fr"): CONNECTION_NOTE_FR,
    ("application", "email", "en"): COLD_EMAIL_EN,
    ("application", "email", "fr"): COLD_EMAIL_FR,
    ("speculative", "linkedin", "en"): SPECULATIVE_NOTE_EN,
    ("speculative", "linkedin", "fr"): SPECULATIVE_NOTE_FR,
    ("speculative", "email", "en"): SPECULATIVE_EMAIL_EN,
    ("speculative", "email", "fr"): SPECULATIVE_EMAIL_FR,
}


def draft_outreach(
    job_title: str,
    company: str,
    contact_name: str,
    contact_title: str = "",
    channel: str = "linkedin",
    lang: str = "en",
    mode: str = "application",
    why_fit: str = "",
) -> dict | None:
    """Draft a connection note or cold email. Returns {channel, subject, body} or None."""
    lang = "fr" if lang == "fr" else "en"
    mode = "speculative" if mode == "speculative" else "application"
    channel = "email" if channel == "email" else "linkedin"

    template = _TEMPLATES[(mode, channel, lang)]
    highlights = _HIGHLIGHTS_FR if lang == "fr" else _HIGHLIGHTS_EN

    prompt = template.format(
        job_title=job_title,
        company=company,
        contact_name=contact_name,
        contact_title=contact_title or ("membre de l'équipe" if lang == "fr" else "team member"),
        highlights=highlights,
        why_fit=why_fit or (f"expérience directement pertinente pour {company}" if lang == "fr"
                            else f"directly relevant experience for {company}"),
    )

    try:
        response = client.messages.create(
            model=settings.outreach_model,
            max_tokens=512,
            messages=[{"role": "user", "content": prompt}],
        )
        text = next((b.text for b in response.content if b.type == "text"), "").strip()
    except Exception as e:
        logger.error("Outreach drafting failed (%s/%s): %s", mode, channel, e)
        return None

    subject = ""
    body = text
    if channel == "email" and "\n" in text:
        subject, body = text.split("\n", 1)
        subject = subject.strip()
        body = body.strip()

    return {"channel": channel, "subject": subject, "body": body}
