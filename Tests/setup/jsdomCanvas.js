// Canvas 2D stub for jsdom tests
if (typeof HTMLCanvasElement !== 'undefined' && !HTMLCanvasElement.prototype.getContext) {
  HTMLCanvasElement.prototype.getContext = () => ({
    clearRect: () => {},
    fillRect: () => {},
    beginPath: () => {},
    moveTo: () => {},
    lineTo: () => {},
    stroke: () => {},
    fill: () => {},
    arc: () => {},
    save: () => {},
    restore: () => {},
    scale: () => {},
    translate: () => {},
    setLineDash: () => {},
    measureText: () => ({ width: 0 }),
    fillText: () => {},
    createLinearGradient: () => ({ addColorStop: () => {} }),
  });
}
