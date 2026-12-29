import { Link } from 'react-router-dom'

/** The frame of the sign-in and sign-up pages: the form beside the home page illustration. */
export function AccountPage({ title, description, children, footer }) {
  return (
    <div className="grid min-h-dvh bg-white lg:grid-cols-2">
      <main className="flex flex-col p-6 sm:p-10">
        <Link to="/home" className="self-start">
          <img src="/logo.svg" alt="Q-ELMS" className="h-6 w-auto" />
        </Link>
        <div className="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center py-10">
          <h1 className="text-[24px] leading-tight font-semibold">{title}</h1>
          <p className="mt-1.5 text-muted">{description}</p>
          <div className="mt-6">{children}</div>
          <p className="mt-6 border-t border-line pt-4 text-muted">{footer}</p>
        </div>
      </main>
      <aside className="hidden items-center justify-center bg-pale-blue p-10 lg:flex">
        <img src="/home/polling-day.svg" alt="" className="w-full max-w-xl" />
      </aside>
    </div>
  )
}
