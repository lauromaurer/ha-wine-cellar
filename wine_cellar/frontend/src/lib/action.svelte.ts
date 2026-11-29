// One request at a time, with its refusal shown as a sentence: shared by the cellar
// view and the layout editor.
import { errorText } from "./cellar";

export class Action {
  /** A request is running; buttons stay disabled until it is done. */
  busy = $state(false);
  /** Why the last request failed ("This row is full."), or "". */
  message = $state("");

  /** Run `work` unless another request is running; on failure show why, then `onError`. */
  async run(work: () => Promise<unknown>, onError?: () => Promise<void>): Promise<void> {
    if (this.busy) return;
    this.busy = true;
    this.message = "";
    try {
      await work();
    } catch (err) {
      this.message = errorText(err);
      await onError?.();
    } finally {
      this.busy = false;
    }
  }
}
