// Polygons colored from a raster: the sidewalk polygons, each pixel taking its color from the
// 2 m shade image at that spot. Drawing the image itself showed 2 m blocks once zoomed in;
// this way the edges are the true sidewalk outlines and the color blends smoothly between cells.

import type { DefaultProps } from "@deck.gl/core";
import { SolidPolygonLayer, type SolidPolygonLayerProps } from "@deck.gl/layers";
import type { RGBA } from "../lib/colors";

const uniformBlock = `\
layout(std140) uniform shadeUniforms {
  vec4 bounds;   // west, south, east, north of the image, in the layer's own units
  vec4 fallback; // color where the image has nothing
} shade;
`;

const shadeModule = {
  name: "shade",
  vs: uniformBlock,
  fs: uniformBlock,
  uniformTypes: { bounds: "vec4<f32>", fallback: "vec4<f32>" },
} as const;

export interface ShadedPolygonProps {
  /** North-up image; transparent where there is no value. */
  shadeImage: ImageData | null;
  /** [west, south, east, north] of the image in the layer's coordinates. */
  shadeBounds: [number, number, number, number];
  /** Color for polygon area the image does not reach. */
  fallbackColor: RGBA;
  textureParameters?: object | null;
}

const defaultProps = {
  shadeImage: { type: "image", value: null, async: true },
  shadeBounds: { type: "array", value: [0, 0, 1, 1] },
  fallbackColor: { type: "color", value: [0, 0, 0, 255] },
  textureParameters: { type: "object", ignore: true, value: null },
} as unknown as DefaultProps<SolidPolygonLayerProps>;

export class ShadedPolygonLayer<DataT = unknown> extends SolidPolygonLayer<DataT, ShadedPolygonProps> {
  static layerName = "ShadedPolygonLayer";
  static defaultProps = defaultProps;

  getShaders(type: string) {
    const shaders = super.getShaders(type);
    return {
      ...shaders,
      modules: [...shaders.modules, shadeModule],
      inject: {
        ...(shaders.inject ?? {}),
        "vs:#decl": "out vec2 shade_uv;",
        "vs:DECKGL_FILTER_GL_POSITION": `
          shade_uv = vec2(
            (geometry.worldPosition.x - shade.bounds.x) / (shade.bounds.z - shade.bounds.x),
            (shade.bounds.w - geometry.worldPosition.y) / (shade.bounds.w - shade.bounds.y));
        `,
        "fs:#decl": "in vec2 shade_uv;\nuniform sampler2D shadeTexture;",
        // Between a cell with a value and an empty one the blend's alpha is the value's weight,
        // so dividing by it gives the value's own color right up to the polygon's edge.
        "fs:DECKGL_FILTER_COLOR": `
          vec4 shadeTexel = texture(shadeTexture, shade_uv);
          color = vec4(shadeTexel.a > 0.02 ? shadeTexel.rgb / shadeTexel.a : shade.fallback.rgb, 1.0);
        `,
      },
    };
  }

  draw(opts: Parameters<SolidPolygonLayer["draw"]>[0]) {
    const { shadeImage, shadeBounds, fallbackColor } = this.props as unknown as {
      shadeImage: unknown; // a texture by now: deck.gl uploads "image" props
      shadeBounds: number[];
      fallbackColor: number[];
    };
    if (!shadeImage) return;
    this.setShaderModuleProps({
      shade: { shadeTexture: shadeImage, bounds: shadeBounds, fallback: fallbackColor.map((c) => c / 255) },
    });
    super.draw(opts);
  }
}

export type ShadedPolygonLayerProps<DataT = unknown> = SolidPolygonLayerProps<DataT> & ShadedPolygonProps;
