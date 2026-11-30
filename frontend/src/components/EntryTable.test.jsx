import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, it, expect } from 'vitest'
import EntryTable from './EntryTable.jsx'

const ENTRIES = [
  {
    id: 1,
    title: 'Dune',
    year: 2021,
    rating: 7.8,
    vote_count: 16081,
    runtime: 155,
    episode_count: null,
    letterboxd_url: null,
  },
  {
    id: 2,
    title: 'Dune: Part Two',
    year: 2024,
    rating: 8.1,
    vote_count: 12000,
    runtime: 166,
    episode_count: null,
    letterboxd_url: null,
  },
  {
    id: 3,
    title: 'Dune: Prophecy',
    year: null,
    rating: null,
    vote_count: 0,
    runtime: null,
    episode_count: 6,
    letterboxd_url: null,
  },
]

const STATS = {
  best_entry: { id: 2, title: 'Dune: Part Two', rating: 8.1 },
  worst_entry: { id: 1, title: 'Dune', rating: 7.8 },
}

describe('EntryTable', () => {
  it('sorts by column and flips direction on a second click', async () => {
    render(<EntryTable entries={ENTRIES} stats={STATS} />)

    const ratingHeader = screen.getByRole('button', { name: /rating/i })
    const user = userEvent.setup()

    await user.click(ratingHeader)
    let rows = screen.getAllByRole('row')
    expect(within(rows[1]).getByText('Dune')).toBeInTheDocument()

    await user.click(ratingHeader)
    rows = screen.getAllByRole('row')
    expect(within(rows[1]).getByText('Dune: Part Two')).toBeInTheDocument()
    // Unrated entries always sink to the bottom.
    expect(within(rows[3]).getByText('Dune: Prophecy')).toBeInTheDocument()
  })

  it('marks the best and weakest entries', () => {
    render(<EntryTable entries={ENTRIES} stats={STATS} />)
    expect(screen.getByText('best')).toBeInTheDocument()
    expect(screen.getByText('weakest')).toBeInTheDocument()
  })
})

it('filters entries by title and shows an empty state when nothing matches', async () => {
  render(<EntryTable entries={ENTRIES} stats={STATS} />)
  const user = userEvent.setup()
  const filter = screen.getByRole('searchbox', { name: /filter entries/i })
  await user.type(filter, 'prophecy')

  const rows = screen.getAllByRole('row')
  expect(rows).toHaveLength(2)
  expect(within(rows[1]).getByText('Dune: Prophecy')).toBeInTheDocument()

  await user.clear(filter)
  await user.type(filter, 'no such title')
  expect(screen.getByText(/No entries match/i)).toBeInTheDocument()
})
