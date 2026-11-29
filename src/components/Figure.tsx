import type { StaticImageData } from "next/image";
import type { ReactNode } from "react";

type Width = "text" | "wide" | "page" | "full";

type FigureProps =
  | {
      /** An imported image file (`import photo from './images/photo.jpg'`) or a URL. */
      src: StaticImageData | string;
      /** Describes the image for readers who cannot see it. Use "" if it is decoration. */
      alt: string;
      caption?: ReactNode;
      width?: Width;
      /** Draw only the <img>, for an image inside a sentence. */
      inline?: boolean;
      children?: never;
    }
  | {
      /** Anything else to frame and caption: a React chart, a video, a table. */
      children: ReactNode;
      caption?: ReactNode;
      width?: Width;
      src?: never;
      alt?: never;
      inline?: never;
    };

/**
 * An image or any other content, with an optional caption and width.
 * Markdown images with a relative path (`![alt](./images/x.png "caption")`) become this.
 */
export default function Figure({
  src,
  alt,
  caption,
  width = "text",
  inline,
  children,
}: FigureProps) {
  // An imported image knows its own size, so the browser can reserve its space before it loads.
  const image =
    src === undefined ? null : typeof src === "string" ? (
      <img src={src} alt={alt} loading="lazy" decoding="async" />
    ) : (
      <img
        src={src.src}
        width={src.width}
        height={src.height}
        alt={alt}
        loading="lazy"
        decoding="async"
      />
    );

  if (inline) return image;
  return (
    <figure className="figure" data-width={width}>
      {image ?? children}
      {caption && <figcaption>{caption}</figcaption>}
    </figure>
  );
}
