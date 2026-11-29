/** A value that is loaded once, on first use, and shared by every cell that awaits it. */
export interface Dataset<T> extends PromiseLike<T> {
  /** Read the shared value. Aborting `signal` cancels this reader only, not other cells. */
  load(signal: AbortSignal): Promise<T>;
}

/**
 * Declare a dataset in MDX, then `await` it inside any async cell:
 *
 *     export const points = defineDataset(() => d3.csv("/data/points.csv", d3.autoType))
 *
 * The loader does not run during the static build. It starts when the first cell reads the
 * dataset in the browser; cells that read it at the same time share one request, and the result
 * is kept for later reads. A failed load is not kept, so the next reader retries.
 */
export function defineDataset<T>(
  loader: (context: { signal: AbortSignal }) => T | PromiseLike<T>,
): Dataset<T> {
  type Request = {
    controller: AbortController;
    promise: Promise<T>;
    readers: number;
    settled: boolean;
  };
  let current: Request | undefined;

  return {
    // `await dataset` and `Promise.all([a, b])` work through this standard PromiseLike method.
    // biome-ignore lint/suspicious/noThenProperty: being awaitable is the point of a Dataset.
    then(onFulfilled, onRejected) {
      return this.load(new AbortController().signal).then(onFulfilled, onRejected);
    },

    load(signal) {
      if (signal.aborted) return Promise.reject(signal.reason);

      if (!current) {
        const controller = new AbortController();
        const request: Request = {
          controller,
          promise: Promise.resolve().then(() => {
            // The reader may already have left (React runs effects twice in development).
            controller.signal.throwIfAborted();
            return loader({ signal: controller.signal });
          }),
          readers: 0,
          settled: false,
        };
        current = request;
        request.promise = request.promise.then(
          (value) => {
            request.settled = true;
            return value;
          },
          (cause: unknown) => {
            request.settled = true;
            if (current === request) current = undefined;
            throw cause;
          },
        );
      }

      const request = current;
      request.readers++;
      return new Promise<T>((resolve, reject) => {
        let released = false;
        // Each reader leaves exactly once. When the last one leaves an unfinished request,
        // the request itself is cancelled.
        function release() {
          if (released) return;
          released = true;
          signal.removeEventListener("abort", abort);
          request.readers--;
          if (!request.settled && request.readers === 0) {
            if (current === request) current = undefined;
            request.controller.abort();
          }
        }
        function abort() {
          release();
          reject(signal.reason);
        }
        signal.addEventListener("abort", abort, { once: true });
        request.promise.then(
          (value) => {
            if (released) return;
            release();
            resolve(value);
          },
          (cause: unknown) => {
            if (released) return;
            release();
            reject(cause);
          },
        );
      });
    },
  };
}
