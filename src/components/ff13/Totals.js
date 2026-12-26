import React from 'react'
import {formatGil, formatNumber} from './format'

function Totals({totals}) {
    const {gil, unbuyable, currentGil, gilToRaise, incentiveChip, perfume} = totals

    return (
        <section className="ffCard ffTotals">
            <h2 className="ffCardTitle">Totals</h2>
            <dl className="ffLines">
                <div className="ffLine">
                    <dt>Gil</dt>
                    <dd><strong>{formatGil(gil)}</strong></dd>
                </div>
                <div className="ffLine">
                    <dt>Current gil</dt>
                    <dd><strong>{formatGil(currentGil)}</strong></dd>
                </div>
                <div className="ffLine">
                    <dt>Gil still needed</dt>
                    <dd><strong>{formatGil(gilToRaise)}</strong></dd>
                </div>
                <div className="ffLine">
                    <dt>{incentiveChip.component.name}s</dt>
                    <dd>
                        <strong>{formatNumber(incentiveChip.count)}</strong>
                        <span className="ffMuted"> ({formatGil(incentiveChip.component.sellPrice)} each)</span>
                    </dd>
                </div>
                <div className="ffLine">
                    <dt>{perfume.component.name}s</dt>
                    <dd>
                        <strong>{formatNumber(perfume.count)}</strong>
                        <span className="ffMuted"> ({formatGil(perfume.component.sellPrice)} each)</span>
                    </dd>
                </div>
            </dl>
            <p className="ffMuted">
                Incentive chips or perfumes needed to cover the gil you still need, sold to a shop for gil. Each line is an alternative, not an addition.
            </p>
            {unbuyable.length > 0 && (
                <p className="ffWarning">
                    Not included in the total (not sold in shops): {unbuyable.join(', ')}
                </p>
            )}
        </section>
    )
}

export default Totals
