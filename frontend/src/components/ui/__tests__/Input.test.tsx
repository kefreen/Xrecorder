import { render, screen, fireEvent } from '@testing-library/react'
import { Input, Textarea } from '../Input'

describe('Input', () => {
  it('renders without label', () => {
    render(<Input placeholder="Enter text" />)
    expect(screen.getByPlaceholderText('Enter text')).toBeInTheDocument()
  })

  it('renders with label', () => {
    render(<Input label="Name" />)
    expect(screen.getByLabelText('Name')).toBeInTheDocument()
  })

  it('shows error message', () => {
    render(<Input label="Email" error="Invalid email" />)
    expect(screen.getByText('Invalid email')).toBeInTheDocument()
  })

  it('shows helper text', () => {
    render(<Input label="Email" helperText="Enter your email" />)
    expect(screen.getByText('Enter your email')).toBeInTheDocument()
  })

  it('hides helper text when error is shown', () => {
    render(<Input label="Email" error="Required" helperText="Enter email" />)
    expect(screen.getByText('Required')).toBeInTheDocument()
    expect(screen.queryByText('Enter email')).not.toBeInTheDocument()
  })

  it('applies error styling', () => {
    render(<Input error="Error" />)
    const input = screen.getByRole('textbox')
    expect(input.className).toContain('border-red-300')
  })

  it('fires onChange', () => {
    const handleChange = jest.fn()
    render(<Input onChange={handleChange} />)
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'test' } })
    expect(handleChange).toHaveBeenCalled()
  })

  it('generates id from label', () => {
    render(<Input label="Full Name" />)
    const input = screen.getByLabelText('Full Name')
    expect(input.id).toBe('full-name')
  })
})

describe('Textarea', () => {
  it('renders with label', () => {
    render(<Textarea label="Description" />)
    expect(screen.getByLabelText('Description')).toBeInTheDocument()
  })

  it('shows error message', () => {
    render(<Textarea error="Required field" />)
    expect(screen.getByText('Required field')).toBeInTheDocument()
  })

  it('shows helper text', () => {
    render(<Textarea helperText="Max 500 chars" />)
    expect(screen.getByText('Max 500 chars')).toBeInTheDocument()
  })
})
