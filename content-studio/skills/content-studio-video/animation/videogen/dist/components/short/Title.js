import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useVideoConfig } from 'remotion';
import { CYAN, TEXT } from '../../design/color.js';
import { FONT_SANS, LINE_HEIGHT, TRACKING, TYPE, WEIGHT } from '../../design/typography.js';
import { portraitVideoBands } from '../../design/surfaces.js';
// Shared scene title: kicker + one-line title, pinned to the top title band.
// Every short renders this so the 52/26 hierarchy is consistent by construction.
export function Title({ children, kicker }) {
    const { width, height } = useVideoConfig();
    const { titleTop, side } = width < height ? portraitVideoBands(width, height) : { titleTop: 56, side: 72 };
    return (_jsxs("div", { "data-chapter-title": true, style: { position: 'absolute', top: titleTop, left: side, right: side, fontFamily: FONT_SANS }, children: [kicker && (_jsx("div", { style: {
                    fontSize: TYPE.kicker,
                    letterSpacing: TRACKING.kicker,
                    color: CYAN,
                    fontWeight: WEIGHT.bold,
                    marginBottom: 12,
                }, children: kicker.toUpperCase() })), _jsx("div", { style: { fontSize: TYPE.title, lineHeight: LINE_HEIGHT.title, color: TEXT, fontWeight: WEIGHT.extraBold }, children: children })] }));
}
