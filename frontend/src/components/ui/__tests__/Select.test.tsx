import { render, screen, fireEvent } from '@testing-library/react'
import { Select } from '../Select'

const options = [
  { value: 'a', label: 'Option A' },
  { value: 'b', label: 'Option B' },
  { value: 'c', label: 'Option C' },
]

describe('Select', () => {
  it('renders all options', () => {
    render(<Select options={options} />)
    expect(screen.getByText('Option A')).toBeInTheDocument()
    expect(screen.getByText('Option B')).toBeInTheDocument()
    expect(screen.getByText('Option C')).toBeInTheDocument()
  })

  it('renders with label', () => {
    render(<Select label="Language" options={options} />)
    expect(screen.getByLabelText('Language')).toBeInTheDocument()
  })

  it('calls onChange with selected value', () => {
    const handleChange = jest.fn()
    render(<Select options={options} onChange={handleChange} />)
    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'b' } })
    expect(handleChange).toHaveBeenCalledWith('b')
  })

  it('shows error message', () => {
    render(<Select options={options} error="Required" />)
    expect(screen.getByText('Required')).toBeInTheDocument()
  })

  it('shows helper text', () => {
    render(<Select options={options} helperText="Choose one" />)
    expect(screen.getByText('Choose one')).toBeInTheDocument()
  })

  it('hides helper text when error', () => {
    render(<Select options={options} error="Error" helperText="Help" />)
    expect(screen.queryByText('Help')).not.toBeInTheDocument()
  })
})
