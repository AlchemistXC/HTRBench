function result = computePowerVsTime(wireGraph, circuit, thermal, roi, calibration)
%COMPUTEPOWERVSTIME Use measured V*I where available and integrate energy.
if nargin < 4, roi = []; end
if nargin < 5, calibration = []; end
thermal.validate();
if isempty(thermal.t_s) || isempty(thermal.V_V)
    error('HTRBench:InvalidLogger', 'Time and voltage samples are required.');
end
timeS = thermal.t_s(:);
voltageV = thermal.V_V(:);
if isempty(thermal.T_wire_C)
    temperatureC = circuit.T_ref_C*ones(size(timeS));
else
    temperatureC = thermal.T_wire_C(:);
end
edgeCount = numel(wireGraph.edges);
edgeFraction = zeros(edgeCount,1);
if ~isempty(roi)
    if isempty(calibration)
        error('HTRBench:InvalidCalibration', 'Calibration is needed for ROI power.');
    end
    dummy = model.HTRItem();
    dummy.wireGraph = wireGraph;
    dummy.circuit = circuit;
    dummy.calibration = calibration;
    metric = physics.evaluateROIMetrics(dummy,roi,temperatureC(1),voltageV(1));
    lengths = [wireGraph.edges.lengthMM]';
    positive = lengths > 0;
    edgeFraction(positive) = metric.edgeLengthROI_mm(positive)./lengths(positive);
end
powerHTRW = zeros(size(timeS));
powerROIW = zeros(size(timeS));
for k = 1:numel(timeS)
    state = physics.electricalState(wireGraph,circuit,temperatureC(k),voltageV(k));
    if ~isempty(thermal.I_A)
        powerHTRW(k) = voltageV(k)*thermal.I_A(k);
        scale = powerHTRW(k)/max(state.P_HTR_W,eps);
    else
        powerHTRW(k) = state.P_HTR_W;
        scale = 1;
    end
    powerROIW(k) = sum(state.edgePowerW.*edgeFraction)*scale;
end
result = struct('t_s',timeS,'P_HTR_W',powerHTRW, ...
    'E_HTR_J',cumtrapz(timeS,powerHTRW), ...
    'P_ROI_W',powerROIW,'E_ROI_J',cumtrapz(timeS,powerROIW), ...
    'T_preview_C',[]);
if isfinite(thermal.C_th_J_K) && thermal.C_th_J_K > 0 && ...
        isfinite(thermal.R_th_K_W) && thermal.R_th_K_W > 0
    ambientC = thermal.T_amb_C(1);
    driveV = voltageV(1);
    equation = @(~,temp) (circuit.dutyCycle*driveV^2/ ...
        physics.evalResistance(circuit,temp) - ...
        (temp-ambientC)/thermal.R_th_K_W)/thermal.C_th_J_K;
    [~,preview] = ode45(equation,timeS,ambientC);
    result.T_preview_C = preview;
end
end
