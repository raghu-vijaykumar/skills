export declare const RADIUS: {
    readonly sm: 6;
    readonly slot: 10;
    readonly card: 14;
    readonly panel: 16;
    readonly queue: 18;
    readonly board: 22;
    readonly pill: 999;
};
export declare const STROKE: {
    readonly hairline: 1;
    readonly thin: 2;
    readonly frame: 3;
};
export declare const OPACITY: {
    readonly muted: 0.55;
    readonly done: 0.92;
    readonly watermark: 0.55;
    readonly glow: 0.85;
};
export declare const BAND: {
    readonly captionY: 0.105;
    readonly titleTop: 96;
    readonly titleSide: 88;
    readonly contentPadding: 48;
};
export declare const portraitVideoBands: (width: number, height: number) => {
    titleTop: number;
    captionTop: number;
    side: number;
};
