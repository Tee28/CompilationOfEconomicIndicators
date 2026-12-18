import "@testing-library/jest-dom/vitest";

// jsdom has no canvas: give ECharts/zrender a no-op 2D context so mount/unmount does not throw.
const noopCtx = new Proxy(
  {},
  {
    get: (_t, p) => (p === "canvas" ? document.createElement("canvas") : p === "measureText" ? () => ({ width: 0 }) : () => undefined),
    set: () => true,
  },
);
HTMLCanvasElement.prototype.getContext = (() => noopCtx) as unknown as HTMLCanvasElement["getContext"];
