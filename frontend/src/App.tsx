import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { UploadPage } from './pages/UploadPage'
import { ResultsPage } from './pages/ResultsPage'
import { ThemeToggle } from './components/ui/ThemeToggle'

export function App() {
  return (
    <BrowserRouter>
      <div className="min-h-dvh bg-surface text-text-primary">
        <header className="sticky top-0 z-40 border-b border-border bg-surface/90 backdrop-blur">
          <div className="mx-auto flex h-14 w-full max-w-7xl items-center justify-between px-4">
            <a href="/" className="flex items-center gap-2 font-bold tracking-tight">
              <span className="flex size-7 items-center justify-center rounded-lg bg-primary text-sm font-black text-on-primary">
                Н
              </span>
              <span className="text-text-primary">НӨАТ Тулгалт</span>
            </a>
            <ThemeToggle />
          </div>
        </header>
        <Routes>
          <Route path="/" element={<UploadPage />} />
          <Route path="/results/:jobId" element={<ResultsPage />} />
        </Routes>
        <footer className="py-6 text-center text-xs text-text-muted">
          НӨАТ-ын тулгалтын систем · дотоод бүртгэл ↔ И-баримт
        </footer>
      </div>
    </BrowserRouter>
  )
}