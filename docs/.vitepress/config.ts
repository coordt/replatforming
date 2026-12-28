import { readdirSync } from 'node:fs'
import { dirname, join, posix } from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vitepress'

const docs = join(dirname(fileURLToPath(import.meta.url)), '..')

// One sidebar group per folder, listing its pages alphabetically.
const group = (dir: string, text: string) => ({
  text,
  collapsed: true,
  items: readdirSync(join(docs, dir))
    .filter((f) => f.endsWith('.md'))
    .sort()
    .map((f) => ({ text: f.replace(/\.md$/, ''), link: `/${dir}/${f.replace(/\.md$/, '')}` })),
})

export default defineConfig({
  title: 'Replatforming',
  description: 'Process (Flow) and data model (Data) for replatforming on-prem applications to Azure.',
  base: '/replatforming/', // project site: coordt.github.io/replatforming/
  srcExclude: ['agents/**', 'walkthrough/zzt/**'],
  cleanUrls: true,
  rewrites: { 'README.md': 'index.md' },
  markdown: {
    config(md) {
      // GitHub draws ```mermaid fences itself; here theme/Mermaid.vue does.
      const fence = md.renderer.rules.fence!
      md.renderer.rules.fence = (tokens, i, ...rest) =>
        tokens[i].info.trim() === 'mermaid'
          ? `<Mermaid code="${encodeURIComponent(tokens[i].content)}" />\n`
          : fence(tokens, i, ...rest)
      // Links that leave the site (skills, tools, GLOSSARY, the walkthrough's data files)
      // point at the GitHub tree instead of 404ing.
      md.core.ruler.push('repo-links', (state) => {
        const dir = posix.dirname(`docs/${state.env.relativePath}`)
        for (const blk of state.tokens)
          for (const t of blk.children ?? []) {
            const href = t.type === 'link_open' ? t.attrGet('href') : null
            if (!href?.startsWith('.')) continue
            const [path, hash = ''] = href.split('#')
            const full = posix.join(dir, path)
            if (!full.startsWith('docs/') || full.startsWith('docs/walkthrough/zzt/'))
              t.attrSet('href', `https://github.com/coordt/replatforming/blob/main/${full}${hash && '#' + hash}`)
          }
      })
    },
  },
  lastUpdated: true,
  themeConfig: {
    search: { provider: 'local' },
    socialLinks: [{ icon: 'github', link: 'https://github.com/coordt/replatforming' }],
    sidebar: [
      { text: 'Home', link: '/' },
      {
        text: 'Flow',
        items: [
          { text: 'Overview', link: '/flow-overview' },
          { text: 'Shared context', link: '/flow-shared-context' },
          { text: 'Communication', link: '/flow-communication' },
          { text: 'Discovery', link: '/flow-discovery' },
          { text: 'Planning', link: '/flow-planning' },
          { text: 'Transformation', link: '/flow-transformation' },
        ],
      },
      {
        text: 'Data',
        items: readdirSync(docs)
          .filter((f) => /^data-.*\.md$/.test(f))
          .sort()
          .map((f) => ({ text: f.replace(/^data-|\.md$/g, ''), link: `/${f.replace(/\.md$/, '')}` })),
      },
      group('walkthrough', 'Walkthrough'),
      { text: 'Adding a capability', link: '/adding-a-capability' },
      group('adr', 'ADRs'),
      group('specs', 'Specs'),
      group('proposals', 'Proposals'),
      group('research', 'Research'),
      group('tasks', 'Tasks'),
    ],
  },
})
