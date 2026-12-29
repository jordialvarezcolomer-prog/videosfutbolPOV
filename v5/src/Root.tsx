import { Composition } from "remotion";
import { GoalVideo, VideoProps } from "./Video";
import { TEST_SHOTS } from "./data/shots";
export const Root: React.FC = () => <Composition id="MessiGetafe" component={GoalVideo} width={1080} height={1920} fps={60} durationInFrames={300} calculateMetadata={({ props }) => ({ durationInFrames: props.list?.length ?? 300 })} defaultProps={{ shots: TEST_SHOTS, ambientAudio: true } as VideoProps} />;
