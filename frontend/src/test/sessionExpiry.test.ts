import { createServer, type Server } from 'node:http'
import { afterAll, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('axios', async () => {
  const actual = await vi.importActual<typeof import('axios')>('axios')
  actual.default.defaults.adapter = 'http'
  return actual
})

import { getAuthToken, listApplications, login, setAuthToken } from '../api/client'

let server: Server

beforeAll(async () => {
  server = createServer((_req, res) => {
    res.statusCode = 401
    res.setHeader('Content-Type', 'application/json')
    res.end(JSON.stringify({ detail: 'Invalid or expired token' }))
  })
  await new Promise<void>((resolve, reject) => {
    server.once('error', reject)
    server.listen(8000, '127.0.0.1', () => resolve())
  })
})

afterAll(async () => {
  await new Promise<void>((resolve, reject) => {
    server.close((err) => (err ? reject(err) : resolve()))
  })
})

function at(pathname: string) {
  const assign = vi.fn()
  Object.defineProperty(window, 'location', {
    configurable: true,
    value: { pathname, href: `http://localhost${pathname}`, assign },
  })
  return assign
}

describe('expired tracker session', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('sends a rejected tracker session to the login page', async () => {
    const assign = at('/tracker')
    setAuthToken('stale.token')

    await expect(listApplications()).rejects.toMatchObject({ response: { status: 401 } })

    expect(getAuthToken()).toBeNull()
    expect(assign).toHaveBeenCalledWith('/login')
  })

  it('leaves a wrong password on the login form', async () => {
    const assign = at('/login')

    await expect(login('zach', 'nope')).rejects.toMatchObject({ response: { status: 401 } })

    expect(assign).not.toHaveBeenCalled()
  })

  it('does not send the public site to the tracker login page', async () => {
    const assign = at('/projects')
    setAuthToken('stale.token')

    await expect(listApplications()).rejects.toMatchObject({ response: { status: 401 } })

    expect(getAuthToken()).toBeNull()
    expect(assign).not.toHaveBeenCalled()
  })
})
