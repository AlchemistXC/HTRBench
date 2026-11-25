function project = createDemoProject()
%CREATEDEMOPROJECT Make two usable, distinct heaters without external data.
project = model.HTRProject("HTRBench デモ");
colors = [0.05,0.43,0.82; 0.88,0.28,0.16];
for specimen = 1:2
    item = model.HTRItem("デモ HTR " + string(specimen));
    item.colorRGB = colors(specimen,:);
    item.calibration = model.CalibrationSpec('movingPtsPx', ...
        [1,1;600,1;600,600;1,600], 'widthMM', 150, ...
        'heightMM', 150, 'pxPerMm', 4, 'originPx', [300,300], ...
        'isCalibrated', true);
    if specimen == 1
        rows = -45:18:45;
        xLeft = -53; xRight = 53;
        item.circuit = model.CircuitSpec('P20_W', 60);
    else
        rows = -48:16:48;
        xLeft = -42; xRight = 56;
        item.circuit = model.CircuitSpec('P20_W', 70);
    end
    pts = zeros(0,2);
    for row = 1:numel(rows)
        if mod(row,2) == 1
            segment = [xLeft,rows(row);xRight,rows(row)];
        else
            segment = [xRight,rows(row);xLeft,rows(row)];
        end
        pts = [pts;segment]; %#ok<AGROW>
    end
    edge = struct('edgeID',int32(1), 'ptsMM',pts, ...
        'lengthMM',sum(vecnorm(diff(pts),2,2)), ...
        'branchID',int32(1), 'isHeating',true);
    item.wireGraph = model.WireGraph(edge, 2, 0, 1);
    mask = false(600,600);
    for k = 1:size(pts,1)-1
        count = max(2,ceil(norm(pts(k+1,:)-pts(k,:))*8));
        x = round(300 + 4*linspace(pts(k,1),pts(k+1,1),count));
        y = round(300 - 4*linspace(pts(k,2),pts(k+1,2),count));
        valid = x >= 1 & x <= 600 & y >= 1 & y <= 600;
        mask(sub2ind(size(mask),y(valid),x(valid))) = true;
    end
    mask = imdilate(mask, strel('disk', 1));
    item.wireMask = mask;
    item.nonHeatingMask = false(size(mask));
    item.padMask = true(size(mask));
    item.rawCarrierMask = true(size(mask));
    item.carrierMask = true(size(mask));
    item.carrierSizeMM = [150,150];
    background = uint8(218*ones(600,600,3));
    background(repmat(mask,1,1,3)) = 40;
    item.rawImage = background;
    item.rectifiedImage = background;
    t = (0:5:300)';
    wireT = 20 + 55*(1-exp(-t/100));
    resistance = item.circuit.referenceResistance() .* ...
        (1 + item.circuit.alpha_per_C*(wireT-20));
    item.thermal = model.ThermalData('t_s',t,'V_V',13.5*ones(size(t)), ...
        'I_A',13.5./resistance,'T_wire_C',wireT, ...
        'T_cu_C',20+22*(1-exp(-t/125)));
    project.addItem(item);
end
project.validate();
end
