import { apiRequest } from './client'
import type { AuthToken, User } from './types'

export interface RegisterInput {
  username: string
  email: string
  password: string
}

export function register(input: RegisterInput): Promise<User> {
  return apiRequest<User>('/auth/register', { method: 'POST', json: input })
}

export interface LoginInput {
  email: string
  password: string
}

export function login(input: LoginInput): Promise<AuthToken> {
  
  return apiRequest<AuthToken>('/auth/login', {
    method: 'POST',
    form: { username: input.email, password: input.password },
  })
}

export function getMe(): Promise<User> {
  return apiRequest<User>('/auth/me')
}


export function setTinvestToken(token: string): Promise<User> {
  return apiRequest<User>('/auth/me/tinvest-token', { method: 'POST', json: { token } })
}


export function setSandboxToken(token: string): Promise<User> {
  return apiRequest<User>('/auth/me/sandbox-token', { method: 'POST', json: { token } })
}
