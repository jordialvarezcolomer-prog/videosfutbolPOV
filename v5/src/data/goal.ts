import perf from "../../../asset-library/v5/performance.json";
/** Prova de 5 s. Tot surt de v5/tools/build.py: recorreguts, passes, tocs i pilota. +X cap a la porteria del Getafe, +Z banda dreta. */
export type Step = { t: number; foot: string; x: number; z: number; v: number };
export type Perf = { hz: number; frames: number; bones: string[]; actors: Record<string, { model: string; offset: number; steps: Step[]; track: number[][] }>; touches: { t: number; foot: string; x: number; z: number }[]; ball: number[][] };
export const PERF = perf as unknown as Perf;
export const ACTORS = PERF.actors;
export const TOUCHES = PERF.touches;
/** Instants en què cada defensa queda superat: el públic puja amb cadascun. */
export const BEATEN = [1.35, 2.45];
/** Nacho entra a escena un cop la càmera ja ha girat: abans passaria per davant de l'objectiu. */
export const ENTERS: Record<string, number> = { nacho: 1.12 };
