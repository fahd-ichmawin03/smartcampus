import React from 'react'
import RequestList from '../RequestList'

export const path = '/traitement'
export const label = 'Traitement des demandes'
export const role = 'Agent administratif'
export const order = 2

export default function Processing({ token, target }) {
  return <RequestList token={token} target={target} agent />
}
