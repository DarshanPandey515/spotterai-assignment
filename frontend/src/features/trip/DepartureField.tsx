import { DatePicker } from '../../components/easyui/date-picker'
import { localDateTime } from '../../lib/dates'

export function DepartureField({
  value,
  onChange,
  className,
  invalid,
  describedBy,
  minDate,
  maxDate,
}: {
  value: string
  onChange: (value: string) => void
  className: string
  invalid: boolean
  describedBy: string
  minDate?: Date
  maxDate?: Date
}) {
  const [day = '', time = ''] = value.split('T')
  const date = day ? new Date(`${day}T00:00`) : null

  return (
    <div className="grid grid-cols-[minmax(0,1fr)_120px] gap-2">
      <DatePicker
        value={date && Number.isFinite(date.getTime()) ? date : null}
        onChange={(selected) =>
          onChange(
            selected ? `${localDateTime(selected).slice(0, 10)}T${time}` : '',
          )
        }
        minDate={minDate}
        maxDate={maxDate}
        className="w-full"
        triggerProps={{
          id: 'departure_at',
          'aria-label': 'Departure date',
          'aria-invalid': invalid,
          'aria-describedby': describedBy,
        }}
      />
      <div className="min-w-0">
        <label htmlFor="departure_time" className="sr-only">
          Departure time
        </label>
        <input
          id="departure_time"
          type="time"
          value={time}
          onChange={(event) => onChange(`${day}T${event.target.value}`)}
          className={className}
          aria-invalid={invalid}
          aria-describedby={describedBy}
        />
      </div>
    </div>
  )
}
