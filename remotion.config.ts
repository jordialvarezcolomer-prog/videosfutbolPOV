import { Config } from "@remotion/cli/config";
Config.setEntryPoint("./src/index.ts");
Config.setPublicDir("./asset-library");
Config.setVideoImageFormat("jpeg");
Config.setJpegQuality(92);
Config.setChromiumOpenGlRenderer(process.env.REMOTION_GL === "angle" ? "angle" : "swangle");
