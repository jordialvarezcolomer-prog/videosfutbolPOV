import { Composition } from "remotion";
import { GoalVideo, VideoProps } from "./Video";
import { GOAL_SHOTS } from "./data/shots";
export const Root: React.FC = () => (
  <Composition id="MessiGetafe" component={GoalVideo} width={1080} height={1920} fps={60} durationInFrames={1890}
    defaultProps={{ shots: GOAL_SHOTS, showSubtitles: true, ambientAudio: true } satisfies VideoProps}
    calculateMetadata={({ props }) => ({ durationInFrames: props.shots.reduce((s, x) => s + x.frames, 0) })} />
);
