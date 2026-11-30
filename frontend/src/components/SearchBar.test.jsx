import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import SearchBar from './SearchBar.jsx'

vi.mock('../api.js', () => ({
  searchTitles: vi.fn(),
}))

import { searchTitles } from '../api.js'

const RESULTS = [
  { id: 1, media_type: 'movie', title: 'Dune', year: 2021, rating: 7.8 },
  { id: 2, media_type: 'movie', title: 'Dune: Part Two', year: 2024, rating: 8.1 },
]

describe('SearchBar', () => {
  beforeEach(() => {
    searchTitles.mockReset()
  })

  it('calls onSelect with the chosen result on Enter', async () => {
    searchTitles.mockResolvedValue({ results: RESULTS })
    const onSelect = vi.fn()
    render(<SearchBar onSelect={onSelect} autoFocus />)

    const input = screen.getByRole('combobox')
    await userEvent.type(input, 'dune')

    await waitFor(() => expect(searchTitles).toHaveBeenCalled(), { timeout: 1000 })
    await waitFor(() => screen.getByText('Dune: Part Two'))

    fireEvent.keyDown(input, { key: 'ArrowDown' })
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    fireEvent.keyDown(input, { key: 'Enter' })

    expect(onSelect).toHaveBeenCalledWith(RESULTS[1])
  })

  it('shows a no-matches message for empty results', async () => {
    searchTitles.mockResolvedValue({ results: [] })
    render(<SearchBar onSelect={() => {}} autoFocus />)

    const input = screen.getByRole('combobox')
    await userEvent.type(input, 'zzzzzzz')

    await waitFor(() => screen.getByText(/No matches/i), { timeout: 1000 })
  })
})
