import type { NarrationCue } from './types.ts';
export declare function cueStart(cues: readonly NarrationCue[], id: string): number;
export declare function wordStart(cues: readonly NarrationCue[], id: string, spoken: string, nth?: number): number;
