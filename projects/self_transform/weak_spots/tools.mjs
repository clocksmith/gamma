// 48 tasks about small tools and languages: eight for each kind, each kind in its own file. CONTRACT.md explains the form.
export const tasks = (await Promise.all(['jq', 'awk', 'regex', 'types', 'rust', 'patch'].map(kind => import(`./tools-${kind}.mjs`)))).flatMap(m => m.tasks);
