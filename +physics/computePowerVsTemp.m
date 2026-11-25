function result = computePowerVsTemp(wireGraph, circuit, temperaturesC, voltagesV)
%COMPUTEPOWERVSTEMP Compute whole-pad and edge R/I/P curves.
if nargin < 3 || isempty(temperaturesC), temperaturesC = 20:5:100; end
if nargin < 4 || isempty(voltagesV), voltagesV = circuit.V_eval_list_V; end
temperaturesC = temperaturesC(:);
voltagesV = voltagesV(:)';
edgeCount = numel(wireGraph.edges);
powerHTRW = zeros(numel(temperaturesC),numel(voltagesV));
currentA = powerHTRW;
equivalentOhm = powerHTRW;
edgePowerW = zeros(edgeCount,numel(temperaturesC),numel(voltagesV));
edgeResistanceOhm = zeros(size(edgePowerW));
for t = 1:numel(temperaturesC)
    for v = 1:numel(voltagesV)
        state = physics.electricalState(wireGraph,circuit,temperaturesC(t),voltagesV(v));
        powerHTRW(t,v) = state.P_HTR_W;
        currentA(t,v) = state.I_A;
        equivalentOhm(t,v) = state.R_HTR_ohm;
        edgePowerW(:,t,v) = state.edgePowerW;
        edgeResistanceOhm(:,t,v) = state.edgeResistanceOhm;
    end
end
result = struct('T_C',temperaturesC,'V_V',voltagesV, ...
    'R_HTR_ohm',equivalentOhm,'I_A',currentA,'P_HTR_W',powerHTRW, ...
    'edgePowerW',edgePowerW,'edgeResistanceOhm',edgeResistanceOhm);
end
