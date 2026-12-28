import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'

// jsdom lacks these browser features.
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} }
if (!HTMLDialogElement.prototype.showModal) {
  HTMLDialogElement.prototype.showModal = function showModal() { this.open = true }
  HTMLDialogElement.prototype.close = function close() { this.open = false }
}
afterEach(() => {
  cleanup()
  localStorage.clear()
  sessionStorage.clear()
})
