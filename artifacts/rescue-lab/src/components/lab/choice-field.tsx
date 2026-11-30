import { type FieldSpec, choiceLabel, fieldHint, fieldLabel } from '@/lib/lab';
import { cn } from '@/lib/utils';

/** Segmented control for on/off and fixed-choice inputs (form values are strings). */
export function ChoiceField({ f, value, onChange, changed, compact = false }: {
  f: FieldSpec; value: string | undefined; onChange: (v: string) => void; changed?: boolean; compact?: boolean;
}) {
  const options = f.bool ? ['false', 'true'] : [...(f.choices ?? [])];
  return (
    <div className="col-span-2 min-w-0" title={fieldHint(f)} role="radiogroup" aria-label={fieldLabel(f)} data-testid={`input-${f.key}`}>
      <span className={cn('flex items-center gap-1 leading-tight mb-1', compact ? 'text-[10.5px] text-muted-foreground' : 'text-[11px] font-medium')}>
        {changed && <span className="h-1.5 w-1.5 rounded-full bg-[#e8b04a] shrink-0" />}{fieldLabel(f)}
      </span>
      <span className={cn('inline-flex rounded border overflow-hidden', changed ? 'border-[#e8b04a]/60' : 'border-input')}>
        {options.map((o) => (
          <button key={o} type="button" role="radio" aria-checked={value === o} onClick={() => onChange(o)} data-testid={`input-${f.key}-${o}`}
            className={cn('px-2.5 py-1', compact ? 'text-[11px]' : 'text-xs', value === o ? 'bg-primary/20 text-primary font-semibold' : 'text-muted-foreground hover:bg-secondary')}>
            {choiceLabel(f, o)}
          </button>
        ))}
      </span>
      <span className={cn('block mt-0.5 leading-snug text-muted-foreground', compact ? 'text-[9.5px]' : 'text-[10px]')}>{fieldHint(f)}</span>
    </div>
  );
}
