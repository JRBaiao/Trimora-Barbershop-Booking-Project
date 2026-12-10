import { IMAGE_WIDTHS, type ImageName } from "./images.generated";

export type { ImageName };

/**
 * `src`, `srcSet` and `sizes` for a photo in public/images, so each device
 * downloads the smallest copy that is sharp enough for it. The copies are made
 * by scripts/build_responsive_images.py.
 *
 * `sizes` describes how wide the image is shown, e.g. "(min-width: 1024px) 25vw, 50vw".
 */
export function responsiveImage(name: ImageName, sizes: string) {
  const widths: readonly number[] = IMAGE_WIDTHS[name];
  const original = widths[widths.length - 1];
  const url = (width: number) => (width === original ? `/images/${name}.webp` : `/images/${name}-${width}.webp`);
  return {
    src: url(original),
    srcSet: widths.map((width) => `${url(width)} ${width}w`).join(", "),
    sizes,
  };
}
