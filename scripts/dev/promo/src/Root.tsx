import React from "react";
import { AbsoluteFill, Composition } from "remotion";
import { END, FPS, H, W } from "./film";
import { Overlay } from "./Overlay";
import { World } from "./World";

const Promo: React.FC = () => <AbsoluteFill style={{ background: "#000" }}><World /><Overlay /></AbsoluteFill>;
export const Root: React.FC = () => <Composition id="Promo" component={Promo} width={W} height={H} fps={FPS} durationInFrames={Math.round(END * FPS)} />;
