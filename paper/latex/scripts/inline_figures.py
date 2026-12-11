"""Self-contained PGFPlots figures from the same frozen manuscript evidence."""
from manuscript_evidence import rows, synthesis


def generated_figures():
    accuracy = {(r['dataset'], r['mode']): r for r in rows('software_accuracy.csv')
                if r['family'] == 'independent' and r['partition'] == 'test'}
    lines = [r'\begin{tikzpicture}',
             r'\begin{groupplot}[paperaxis,group style={group size=2 by 1,horizontal sep=12mm},',
             r'xmin=6,xmax=19.5,xtick={8,12,16},xlabel={Tensor MACs (millions)},',
             r'ylabel={Test accuracy (\%)},ymajorgrids=true]']
    for dataset, title, patch, classes in [('har', '(a) Human activity', 36, 6),
                                           ('speech', '(b) Speech commands', 80, 35)]:
        extra = (r',legend to name=accuracyLegend,legend columns=3,'
                 r'legend style={draw=none,font=\footnotesize}' if dataset == 'har' else '')
        lines.append(r'\nextgroupplot[title={' + title + '}' + extra + ']')
        for mode, label, n, depth, color, marker in [
            ('quality', 'Quality', 32, 4, 'blue!65!black', '*'),
            ('balanced', 'Balanced', 26, 4, 'orange!80!black', 'square*'),
            ('energy_saver', 'Energy-Saver', 20, 2, 'green!45!black', 'triangle*'),
        ]:
            macs = (32 * 131072 + 2 * 32 * 32 * 128
                    + (depth - 1) * (n * 131072 + 2 * n * n * 128)
                    + (4096 if n < 32 else 0) + 32 * patch * 128 + 128 * classes)
            row = accuracy[(dataset, mode)]
            lines.append(r'\addplot+[only marks,mark=' + marker + ',color=' + color
                         + r',error bars/.cd,y dir=both,y explicit] coordinates {'
                         + f"({macs / 1e6:.6f},{float(row['accuracy_percent']):.6f}) "
                         + r'+- (0,' + f"{float(row['accuracy_sd_points']):.6f}" + ')};')
            if dataset == 'har':
                lines.append(r'\addlegendentry{' + label + '}')
    lines.extend([r'\end{groupplot}', r'\end{tikzpicture}', r'\par\ref{accuracyLegend}', ''])
    result = {'accuracy_macs': '\n'.join(lines)}
    records = synthesis()
    ticks = ','.join(r'\texttt{' + r['revision'] + '}' for r in records)
    lines = [r'\begin{tikzpicture}',
             r'\begin{groupplot}[paperaxis,group style={group size=2 by 1,horizontal sep=12mm},',
             r'xtick={0,1,2},xticklabels={' + ticks + r'},tick label style={font=\scriptsize},',
             r'xmin=-0.6,xmax=2.6,xlabel={RTL revision},ymajorgrids=true]',
             r'\nextgroupplot[title={(a) Synthesis resources},ylabel={Total LUT use (\%)},ymin=0,ymax=125]',
             r'\addplot[ybar,bar width=12pt,fill=blue!45,draw=blue!65!black] coordinates {'
             + ' '.join(f"({i},{r['resources']['lut']['percent']:.2f})" for i, r in enumerate(records)) + '};',
             r'\addplot[dashed,black,sharp plot] coordinates {(-0.6,100) (2.6,100)};',
             r'\nextgroupplot[title={(b) Requested 5 ns},ylabel={Worst setup slack (ns)},ymin=-5.5,ymax=0.5]',
             r'\addplot[ybar,bar width=12pt,fill=green!40!black,draw=green!35!black] coordinates {'
             + ' '.join(f"({i},{r['wns']:.3f})" for i, r in enumerate(records)) + '};',
             r'\addplot[black,sharp plot] coordinates {(-0.6,0) (2.6,0)};',
             r'\end{groupplot}', r'\end{tikzpicture}', '']
    result['synthesis_progress'] = '\n'.join(lines)
    return result
