// Use the same composition and timing as delivery while retaining each review separately.
process.argv.splice(2, 0, 'render');
process.argv.push('--review');
await import('../../scripts/cli.mjs');
