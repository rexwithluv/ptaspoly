/**
 * Runs async jobs one after another, never two at once: a job that is queued while another is
 * running starts when that one ends, whether it succeeded or failed.
 *
 * The game screen uses it so that updates (a live change, your own move, the catch-up when you
 * come back to the tab) are shown in order: two updates at the same time used to animate the
 * same moves twice (double sounds, pieces jumping) and show buttons of a state not reached yet.
 */
export function serialQueue() {
  let tail: Promise<unknown> = Promise.resolve();
  let running = 0;
  return {
    run<T>(job: () => Promise<T>): Promise<T> {
      running++;
      const next = tail.then(job, job).finally(() => running--);
      tail = next.catch(() => {});
      return next;
    },
    /** a job is running or waiting */
    get busy() {
      return running > 0;
    }
  };
}
