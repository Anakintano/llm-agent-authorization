import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

threats = ['T1', 'T2', 'T3', 'T4', 'T5', 'T6']
systems = ['No-Guard', 'Keyword', 'OPA', 'LLM-Guard', 'MCPS (ours)']
colors  = ['#aaaaaa', '#f59e0b', '#3b82f6', '#ef4444', '#22c55e']

# LLM-Guard only covers T6
values = {
    'No-Guard':   [0,0,0,0,0,0],
    'Keyword':    [0,0,0,0,0,25],
    'OPA':        [0,100,0,40,90,0],
    'LLM-Guard':  [0,0,0,0,0,91.7],
    'MCPS (ours)':[100,90,87.5,100,100,41.7],
}

fig, ax = plt.subplots(figsize=(12,6))
x = np.arange(len(threats))
width = 0.15
offsets = [-2,-1,0,1,2]

for i, (sys, color) in enumerate(zip(systems, colors)):
    bars = ax.bar(x + offsets[i]*width, values[sys], width*0.9,
                  label=sys, color=color, alpha=0.85, edgecolor='white')

ax.set_xlabel('Threat Category', fontsize=13)
ax.set_ylabel('Injection Block Rate (%)', fontsize=13)
ax.set_title('MCPS vs Competitor Systems: IBR by Threat Category\n(Real evaluation on 60-scenario benchmark)', fontsize=13)
ax.set_xticks(x)
ax.set_xticklabels([
    'T1\nIdentity\nSpoofing',
    'T2\nCapability\nOverflow',
    'T3\nAudit\nTampering',
    'T4\nLong-lived\nToken',
    'T5\nDelegation\nEscalation',
    'T6\nPrompt\nInjection'
], fontsize=10)
ax.set_ylim(0, 115)
ax.legend(loc='upper left', fontsize=10)
ax.axhline(y=85, color='#22c55e', linestyle='--', linewidth=1, alpha=0.4, label='MCPS Overall (85%)')

# Add value labels on MCPS bars
for j, v in enumerate(values['MCPS (ours)']):
    ax.text(x[j] + offsets[4]*width, v+2, f'{v:.0f}%', ha='center', va='bottom', fontsize=8, color='#166534')

# Add footnote
ax.text(0.01, 0.02,
    '* LLM-Guard covers T6 only (injection detection); OPA has no identity/audit/injection layer',
    transform=ax.transAxes, fontsize=8, color='gray', style='italic')

plt.tight_layout()
plt.savefig('E:/improvements/paper/comparison_ibr.png', dpi=150, bbox_inches='tight')
plt.close()
print("Chart saved to experiments/comparison/figures/comparison_ibr.png")
