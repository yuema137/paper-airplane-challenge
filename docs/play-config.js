/* Single configuration file for the Paper Airplane Challenge online simulator.
 * Leave apiBase empty for same-origin hosting, or set it to the simulator backend URL
 * when deployed on GitHub Pages (for example: 'https://pc1.lilab.ucsd.edu').
 *
 * The three default throws are bundled under defaultsDir so pressing Fly with default
 * settings replays instantly even when the backend is asleep or unavailable.
 */
window.PLAY_CONFIG = Object.assign(
  {
    apiBase: 'https://pc1.lilab.ucsd.edu',
    defaultsDir: 'play-defaults',
  },
  window.PLAY_CONFIG || {}
);
