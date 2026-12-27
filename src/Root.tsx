import { Composition } from "remotion";
import { GoalVideo, VideoProps } from "./Video";
import { TEST_SHOTS } from "./data/shots";
export const Root: React.FC = () => (
  <Composition id="CameraTest" component={GoalVideo} width={1080} height={1920} fps={60} durationInFrames={720}
    defaultProps={{ shots: TEST_SHOTS, showSubtitles: true, ambientAudio: true } satisfies VideoProps}
    calculateMetadata={({ props }) => ({ durationInFrames: props.shots.reduce((s, x) => s + x.frames, 0) })} />
);
