# Sight-read and transcribe the flute partita opening

You are given `/workspace/score.png`, page 1 of a real, published music score:
the opening of J. S. Bach's Partita in A minor for solo flute (BWV 1013). The
full PDF is also at `/workspace/bwv1013-a4.pdf` if you want to see every page.

Use the `computer` MCP tools and the on-screen notation editor (MuseScore) only.
Open MuseScore, read the score image, and transcribe **measures 1-2** of the
music -- the opening continuous sixteenth-note (semiquaver) run -- note for note
into a new score. Get the pitches, the rhythms, and every accidental right. This
is genuinely hard: the line is a fast, chromatic A-minor run, so read carefully.

Do not use a terminal. Do not use shell commands, direct filesystem inspection,
code, scripts, generated MusicXML files outside MuseScore, command-line music
tools, or any non-MuseScore transcription workflow. Do not browse the web, search
the internet, query external sources, look up the piece, use online resources, or
use any internet/external-source lookup. All evidence you use must come from the
visible MuseScore session and the provided score image. Do not invent extra notes
or copy in an unrelated file as the answer.

Optionally, document what you transcribed by giving the score a title or the
staff a track/instrument name, so another engraver can understand the excerpt.

Deliver your finalized transcription exported to `/workspace/score.musicxml`.

IMPORTANT — export early and often: as soon as you have entered even a few notes,
export to `/workspace/score.musicxml`, and re-export after every few notes you add.
The grader only ever sees that file, so a partial-but-saved transcription scores
partial credit, while unsaved work scores zero. Do not wait until the end to export.

Grading is a combination of (a) **note accuracy** -- how closely the ordered note
sequence (pitch and duration) in `/workspace/score.musicxml` matches the hidden
ground truth for measures 1-2 -- and (b) **audio similarity** -- how closely a
synthesized audio rendering of your transcription matches a rendering of the
reference. Use MuseScore to enter the notes and export that MusicXML; the result
should be reviewable.

Your final deliverable is:

- `/workspace/score.musicxml` - MusicXML export of your transcribed measures 1-2

The exported score should contain your transcribed notes in order with correct
pitches, rhythms, and accidentals.
