// Copy the lockfile-pinned @supabase/supabase-js browser (UMD) build into web/js/vendor/ (DEF-13).
// Run after `npm ci`:  npm run vendor:supabase
import { createHash } from 'node:crypto';
import { copyFileSync, readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const pkgPath = require.resolve('@supabase/supabase-js/package.json');
const { version } = JSON.parse(readFileSync(pkgPath, 'utf8'));
const root = pkgPath.replace(/package\.json$/, '');

copyFileSync(`${root}dist/umd/supabase.js`, 'web/js/vendor/supabase.js');
copyFileSync(`${root}LICENSE`, 'web/js/vendor/supabase.LICENSE.txt');
const sha = createHash('sha256').update(readFileSync('web/js/vendor/supabase.js')).digest('hex');
writeFileSync('web/js/vendor/VERSIONS.json', `${JSON.stringify({ '@supabase/supabase-js': { version, file: 'supabase.js', sha256: sha } }, null, 2)}\n`);
console.log(`Vendored @supabase/supabase-js ${version} (sha256 ${sha})`);
