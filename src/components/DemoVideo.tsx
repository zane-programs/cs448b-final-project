"use client";

import { useRef } from "react";

/** The files found in public/video/ at build time (see findDemoVideo in app/[[...slug]]/page.tsx). */
export type DemoVideoFiles = { src: string; poster?: string; captions?: string };

/**
 * A "Play demo video" button that opens the video in a modal dialog.
 *
 * play() is called inside the click, so the browser lets it start with sound. The native
 * <dialog> handles Esc, traps focus and returns it to the button when it closes.
 */
export default function DemoVideo({ src, poster, captions }: DemoVideoFiles) {
  const dialog = useRef<HTMLDialogElement>(null);
  const video = useRef<HTMLVideoElement>(null);

  function open() {
    dialog.current?.showModal();
    video.current?.play().catch(() => {});
  }

  return (
    <>
      <button type="button" className="demo-video-button" onClick={open}>
        <span aria-hidden="true" className="demo-video-play" />
        Play demo video
      </button>
      {/* biome-ignore lint/a11y/useKeyWithClickEvents: esc is the keyboard way to close */}
      <dialog
        ref={dialog}
        className="demo-video-dialog"
        aria-label="Demo video"
        onClose={() => video.current?.pause()}
        // a click on the dialog box itself rather than its contents is a click on the backdrop
        onClick={(event) => event.target === dialog.current && dialog.current.close()}
      >
        <button
          type="button"
          className="demo-video-close"
          aria-label="Close video"
          onClick={() => dialog.current?.close()}
        >
          ×
        </button>
        {/* biome-ignore lint/a11y/useMediaCaption: captions are added when demo.vtt exists */}
        <video ref={video} src={src} poster={poster} controls playsInline preload="none">
          {captions && (
            <track kind="captions" srcLang="en" label="English" src={captions} default />
          )}
        </video>
      </dialog>
    </>
  );
}
