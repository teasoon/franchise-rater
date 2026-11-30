import { render, screen, waitFor } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import ResultsView from './ResultsView.jsx'

vi.mock('../api.js', () => ({ getFranchise: vi.fn() }))
import { getFranchise } from '../api.js'

const FRANCHISE = {
  id: 438631,
  media_type: 'movie',
  title: 'Dune',
  year: 2021,
  poster_url: null,
  letterboxd_url: 'https://letterboxd.com/film/dune/',
  franchise: { id: 726871, name: 'Dune Collection' },
  entries: [
    { id: 438631, title: 'Dune', year: 2021, rating: 7.8, vote_count: 16081, runtime: 155, episode_count: null, poster_url: null, letterboxd_url: 'https://letterboxd.com/film/dune/' },
  ],
  stats: {
    entry_count: 1,
    weighted_average_rating: 7.8,
    unweighted_average_rating: 7.8,
    total_runtime_minutes: 155,
    total_runtime_hours: 2.58,
    rating_per_hour: 3.02,
    trend: 'flat',
    trend_slope: 0,
    best_entry: { id: 438631, title: 'Dune', rating: 7.8 },
    worst_entry: { id: 438631, title: 'Dune', rating: 7.8 },
  },
}

describe('ResultsView', () => {
  beforeEach(() => getFranchise.mockReset())

  it('renders stats once the franchise loads', async () => {
    getFranchise.mockResolvedValue(FRANCHISE)
    render(
      <ResultsView
        selection={{ id: 438631, media_type: 'movie', title: 'Dune', year: 2021 }}
        compare={null}
        onCompare={() => {}}
        onClearCompare={() => {}}
        onBack={() => {}}
      />,
    )
    await waitFor(() => screen.getByText('Dune Collection · 1 films'))
    expect(screen.getByText('7.8/10')).toBeInTheDocument()
  })

  it('renders without crashing for a valid selection', async () => {
    getFranchise.mockResolvedValue(FRANCHISE)
    const { container } = render(
      <ResultsView
        selection={{ id: 438631, media_type: 'movie', title: 'Dune', year: 2021 }}
        compare={null}
        onCompare={() => {}}
        onClearCompare={() => {}}
        onBack={() => {}}
      />,
    )
    expect(container).toBeTruthy()
  })
})
