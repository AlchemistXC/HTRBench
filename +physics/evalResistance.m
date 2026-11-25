function resistanceOhm = evalResistance(circuit, temperatureC)
%EVALRESISTANCE Evaluate a positive R(T) curve for a CircuitSpec.
if ~isa(circuit,'model.CircuitSpec')
    error('HTRBench:InvalidCircuit', 'Expected model.CircuitSpec.');
end
deltaC = temperatureC-circuit.T_ref_C;
referenceOhm = circuit.referenceResistance();
switch string(circuit.rtMode)
    case "linear"
        resistanceOhm = referenceOhm .* (1+circuit.alpha_per_C.*deltaC);
    case "poly"
        multiplier = ones(size(deltaC));
        for k = 1:numel(circuit.polyCoeffs)
            multiplier = multiplier+circuit.polyCoeffs(k).*deltaC.^k;
        end
        resistanceOhm = referenceOhm.*multiplier;
    case "table"
        resistanceOhm = interp1(circuit.tableT_C,circuit.tableR_ohm, ...
            temperatureC,'pchip','extrap');
    otherwise
        error('HTRBench:InvalidCircuit', 'Unknown R(T) mode.');
end
if any(~isfinite(resistanceOhm(:))) || any(resistanceOhm(:) <= 0)
    error('HTRBench:NonPositiveResistance', 'R(T) must remain strictly positive.');
end
end
