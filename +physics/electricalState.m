function state = electricalState(wireGraph, circuit, temperatureC, voltageV)
%ELECTRICALSTATE Distribute branch current and Joule power by resistance.
if ~isa(wireGraph,'model.WireGraph') || ~isa(circuit,'model.CircuitSpec')
    error('HTRBench:InvalidArgument', 'Expected WireGraph and CircuitSpec.');
end
validateattributes(voltageV, {'numeric'}, {'scalar','real','finite','nonnegative'});
edgeCount = numel(wireGraph.edges);
if isscalar(temperatureC), temperatureC = repmat(temperatureC,edgeCount,1); end
if numel(temperatureC) ~= edgeCount
    error('HTRBench:InvalidTemperature', 'Temperature must be scalar or one value per edge.');
end
edgeResistanceOhm = zeros(edgeCount,1);
edgePowerW = zeros(edgeCount,1);
heating = find([wireGraph.edges.isHeating]);
if isempty(heating)
    error('HTRBench:EmptyWireGraph', 'A heating wire is required for power calculations.');
end
referenceOhm = circuit.referenceResistance();
referenceCurveOhm = physics.evalResistance(circuit,circuit.T_ref_C);
multiplier = physics.evalResistance(circuit,temperatureC(:)) ./ referenceCurveOhm;
if string(circuit.topology) == "series"
    groups = {heating(:)};
    branchReferenceOhm = referenceOhm;
else
    ids = unique(double([wireGraph.edges(heating).branchID]));
    groups = cell(1,numel(ids));
    lengths = zeros(1,numel(ids));
    for b = 1:numel(ids)
        groups{b} = heating(double([wireGraph.edges(heating).branchID]) == ids(b));
        lengths(b) = sum([wireGraph.edges(groups{b}).lengthMM]);
    end
    if any(lengths <= 0)
        error('HTRBench:InvalidCircuit', 'Every heating branch needs positive length.');
    end
    if ~isempty(circuit.branchR20_ohm)
        if numel(circuit.branchR20_ohm) ~= numel(groups)
            error('HTRBench:InvalidCircuit', 'Branch reference resistance count mismatch.');
        end
        branchReferenceOhm = circuit.branchR20_ohm(:)';
    else
        resistancePerMM = referenceOhm*sum(1./lengths);
        branchReferenceOhm = resistancePerMM*lengths;
    end
end
branchResistanceOhm = zeros(1,numel(groups));
branchCurrentA = zeros(1,numel(groups));
for b = 1:numel(groups)
    indices = groups{b};
    lengths = [wireGraph.edges(indices).lengthMM]';
    totalLengthMM = sum(lengths);
    if totalLengthMM <= 0
        error('HTRBench:InvalidCircuit', 'Heating length must be positive.');
    end
    edgeResistanceOhm(indices) = branchReferenceOhm(b)*lengths./totalLengthMM .* ...
        multiplier(indices);
    branchResistanceOhm(b) = sum(edgeResistanceOhm(indices));
    branchCurrentA(b) = voltageV/branchResistanceOhm(b);
    edgePowerW(indices) = circuit.dutyCycle*branchCurrentA(b)^2 .* ...
        edgeResistanceOhm(indices);
end
state = struct('edgeResistanceOhm',edgeResistanceOhm, ...
    'edgePowerW',edgePowerW,'branchResistanceOhm',branchResistanceOhm, ...
    'branchCurrentA',branchCurrentA, ...
    'R_HTR_ohm',1/sum(1./branchResistanceOhm), ...
    'I_A',circuit.dutyCycle*sum(branchCurrentA), ...
    'P_HTR_W',sum(edgePowerW));
end
