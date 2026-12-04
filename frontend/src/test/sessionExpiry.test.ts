import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { AxiosResponse, InternalAxiosRequestConfig } from 'axios'

vi.mock('axios', async () => {
  const actual = await vi.importActual<typeof import('axios')>('axios')
  actual.default.defaults.adapter = (config) => {
    const response = {
      data: { detail: 'Invalid or expired token' },
      status: 401,
      statusText: 'Unauthorized',
      headers: {},
      config,
    } as AxiosResponse
    return Promise.reject(new actual.default.AxiosError(
      'Request failed with status code 401',
      'ERR_BAD_REQUEST',
      config as InternalAxiosRequestConfig,
      {},
      response,
    ))
  }
  return actual
})

import { getAuthToken, listApplications, login, setAuthToken } from '../api/client'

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
