import React from 'react'
import RequestList from '../RequestList'

export const path = '/demandes'
export const label = 'Mes demandes'
export const role = 'Étudiant'
export const order = 2

export default function Requests({ token, target }) {
  return <RequestList token={token} target={target} />
}
