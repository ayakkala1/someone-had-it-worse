import { useEffect, useRef, useState } from 'react'
import { drawPass, type Format, type PassImage } from '../utils/share'
import { href } from '../utils/router'

export function ShareButton({ image, path, label = 'Share this pass', className = 'btn btn-amber' }: { image: PassImage; path: string; label?: string; className?: string }) {
  const [open, setOpen] = useState(false)
  return <><button type="button" className={className} onClick={() => setOpen(true)}>{label}</button>{open && <Dialog image={image} path={path} onClose={() => setOpen(false)} />}</>
}

function Dialog({ image, path, onClose }: { image: PassImage; path: string; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  const [format, setFormat] = useState<Format>('portrait')
  const [out, setOut] = useState<{ blob: Blob; url: string }>()
  const [note, setNote] = useState('')
  const name = `someone-had-it-worse-${image.id}-${image.date}-${format}.png`

  useEffect(() => { ref.current?.showModal() }, [])
  useEffect(() => {
    let url = '', on = true
    setOut(undefined)
    drawPass(image, format).then((blob) => { if (on) setOut({ blob, url: (url = URL.createObjectURL(blob)) }) }, () => on && setNote('This browser could not print the image.'))
    return () => { on = false; if (url) URL.revokeObjectURL(url) }
  }, [image, format])

  const file = out && new File([out.blob], name, { type: 'image/png' })
  const canShare = !!file && !!navigator.canShare?.({ files: [file] })
  const link = location.origin + href(path)

  return (
    <dialog ref={ref} onClose={onClose} onClick={(e) => e.target === ref.current && ref.current?.close()} aria-label="Share this boarding pass"
      className="paper on-paper m-auto max-h-[94dvh] w-[min(94vw,54rem)] overflow-auto backdrop:bg-black/80">
      <div className="grid gap-6 p-5 sm:grid-cols-[1fr_15rem] sm:p-8">
        <div className="grid min-h-60 place-items-center bg-terminal p-3">
          {out ? <img src={out.url} alt={`Boarding pass image for ${image.id}`} className="max-h-[56dvh] w-auto sm:max-h-[74dvh]" /> : <p className="label text-dim">{note || 'Printing'}</p>}
        </div>
        <div className="flex flex-col gap-3">
          <h2 className="text-5xl uppercase">Declare it</h2>
          <p className="mb-2 text-base">Nothing to pay. You have paid enough.</p>
          <fieldset className="grid grid-cols-2 border-2 border-terminal">
            <legend className="sr-only">Image shape</legend>
            {(['portrait', 'square'] as const).map((x) => (
              <label key={x} className="cursor-pointer py-2.5 text-center font-sign text-xl font-extrabold uppercase has-checked:bg-terminal has-checked:text-paper has-focus-visible:outline-3">
                <input type="radio" name="format" className="sr-only" checked={format === x} onChange={() => setFormat(x)} />{x}
              </label>
            ))}
          </fieldset>
          {canShare && <button type="button" className="btn" onClick={() => navigator.share({ files: [file], title: 'Someone Had It Worse', url: link }).catch(() => {})}>Send to a friend</button>}
          {out && <a className="btn" href={out.url} download={name}>Save image</a>}
          <button type="button" className="btn" onClick={() => navigator.clipboard.writeText(link).then(() => setNote('Link copied.'), () => setNote(link))}>Copy link</button>
          <p role="status" className="min-h-6 break-all text-sm">{out ? note : ''}</p>
          <button type="button" className="label mt-auto min-h-11 self-start underline underline-offset-4" onClick={() => ref.current?.close()}>Close</button>
        </div>
      </div>
    </dialog>
  )
}
