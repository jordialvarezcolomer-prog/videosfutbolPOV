import { Composition } from "remotion";
import { GoalVideo, VideoProps } from "./Video";
import { GOAL_SHOTS, REVIEW_SHOTS } from "./data/shots";
export const Root: React.FC = () => (<>
  <Composition id="MessiGetafe" component={GoalVideo} width={1080} height={1920} fps={60} durationInFrames={2000}
    defaultProps={{ shots: GOAL_SHOTS, showSubtitles: true, ambientAudio: true } satisfies VideoProps}
    calculateMetadata={({ props }) => ({ durationInFrames: props.shots.reduce((s, x) => s + x.frames, 0) })} />
  <Composition id="MotionReview" component={GoalVideo} width={960} height={540} fps={60} durationInFrames={1080} defaultProps={{ shots: REVIEW_SHOTS, showSubtitles: false, ambientAudio: false } satisfies VideoProps} />
</>);
