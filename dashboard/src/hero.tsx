import type { PointerEvent } from 'react'
import logo from './assets/hero-logo.svg?raw'
import { CopyButton } from './ui'

/** The outline copies behind the logo follow the pointer a little. */
function tilt(e: PointerEvent<HTMLElement>) {
  if (e.pointerType !== 'mouse') return
  const b = e.currentTarget.getBoundingClientRect()
  e.currentTarget.style.setProperty('--mx', `${(((e.clientX - b.left) / b.width - 0.5) * -16).toFixed(1)}px`)
  e.currentTarget.style.setProperty('--my', `${(((e.clientY - b.top) / b.height - 0.5) * -12).toFixed(1)}px`)
}

export function Hero() {
  const cmd = `claude mcp add --transport http dejafix ${window.location.origin}/mcp`
  return (
    <section className="hero dark" onPointerMove={tilt}>
      <div className="hero-grid" aria-hidden />
      <pre className="hero-code hero-a" aria-hidden><i>$ git push</i>{'\n'}<b>Permission denied</b>{'\n'}(publickey)</pre>
      <pre className="hero-code hero-b" aria-hidden><i>$ git push</i>{'\n'}<b>Permission denied</b>{'\n'}<em>↺ déjà vu, fix found</em></pre>
      <div className="relative mx-auto flex max-w-[1240px] flex-col items-center px-4 pt-8 pb-12 text-center sm:px-6 sm:pt-10 sm:pb-14">
        <div className="w-full max-w-[600px]" dangerouslySetInnerHTML={{ __html: logo }} />
        <h2 className="hero-up mt-5 text-[30px] leading-tight font-bold tracking-tight text-white sm:text-[46px]">
          Never fix the same error twice.
        </h2>
        <div className="hero-up mt-6 flex flex-wrap justify-center gap-3" style={{ animationDelay: '1.35s' }}>
          <a href="#dashboard" className="hero-cta">See it live</a>
          <a href="#connect" className="hero-ghost">Connect your AI →</a>
        </div>
        <div className="hero-up hero-term" style={{ animationDelay: '1.5s' }}>
          <div className="flex gap-1.5 border-b border-white/10 px-3.5 py-2.5" aria-hidden>
            <span className="h-2.5 w-2.5 rounded-full bg-[#ff5f57]" /><span className="h-2.5 w-2.5 rounded-full bg-[#febc2e]" /><span className="h-2.5 w-2.5 rounded-full bg-[#28c840]" />
          </div>
          <div className="flex items-center gap-3 px-3.5 py-3">
            <code className="min-w-0 flex-1 truncate text-left font-mono text-[13px] text-[#d7efe5]">{cmd}</code>
            <CopyButton text={cmd} />
          </div>
        </div>
      </div>
    </section>
  )
}
