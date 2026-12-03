// A pure lookup keeps authored motion tied to the performed voice. Rebuilding
// the narration replaces the cue data and moves every dependent visual event.
export function cueStart(cues, id) {
    const cue = cues.find((item) => item.id === id);
    if (!cue)
        throw new Error(`Missing narration cue: ${id}`);
    return cue.startSeconds;
}
export function wordStart(cues, id, spoken, nth = 0) {
    const cue = cues.find((item) => item.id === id);
    if (!cue)
        throw new Error(`Missing narration cue: ${id}`);
    if (!cue.words?.length)
        throw new Error(`Narration cue has no measured words: ${id}`);
    const clean = (value) => value.toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');
    const matches = cue.words.filter((item) => clean(item.text) === clean(spoken));
    if (!matches[nth])
        throw new Error(`Missing measured word ${spoken} (${nth}) in ${id}`);
    return matches[nth].startSeconds;
}
