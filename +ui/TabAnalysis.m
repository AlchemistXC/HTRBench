classdef TabAnalysis < handle
    % Single-HTR electrical, ROI and thermal analysis.
    properties
        App
        Tab
        ImageAxes
        TempAxes
        TimeAxes
        MetricsTable
        ROIHandle
        IsSyncing = false
        XField
        YField
        WField
        HField
        AngleField
        ShapeField
        VoltageField
        PowerField
        AlphaField
        DutyField
        SigmaField
        EtaField
        TopologyField
        RTModeField
    end
    methods
        function view = TabAnalysis(app,parent)
            view.App = app;
            view.Tab = uitab(parent,'Title','3  解析');
            outer = uigridlayout(view.Tab,[2,1]);
            outer.RowHeight = {'2x','1x'};
            top = uigridlayout(outer,[1,2]);
            top.Layout.Row = 1;
            top.ColumnWidth = {'3x',370};
            view.ImageAxes = uiaxes(top);
            view.ImageAxes.Layout.Column = 1;
            controls = uigridlayout(top,[12,4]);
            controls.Layout.Column = 2;
            controls.ColumnWidth = {65,'1x',65,'1x'};
            controls.RowHeight = [repmat({26},1,11), {'1x'}];
            controls.RowSpacing = 3;
            controls.Padding = [4,4,4,4];
            view.XField = view.numeric(controls,1,1,'X (mm)',0);
            view.YField = view.numeric(controls,1,3,'Y (mm)',0);
            view.WField = view.numeric(controls,2,1,'W (mm)',40);
            view.HField = view.numeric(controls,2,3,'H (mm)',40);
            view.AngleField = view.numeric(controls,3,1,'角度 °',0);
            view.label(controls,3,3,'形状');
            view.ShapeField = uidropdown(controls, ...
                'Items',{'長方形','円形','多角形'}, ...
                'ItemsData',{'rect','circle','poly'}, ...
                'ValueChangedFcn',@(~,~)app.guarded(@()view.numericChanged()));
            view.ShapeField.Layout.Row = 3;
            view.ShapeField.Layout.Column = 4;
            view.VoltageField = view.numeric(controls,4,1,'V (V)',13.5);
            view.PowerField = view.numeric(controls,4,3,'P20 (W)',60);
            view.AlphaField = view.numeric(controls,5,1,'α /°C',0.002);
            view.DutyField = view.numeric(controls,5,3,'PWM',1);
            view.SigmaField = view.numeric(controls,6,1,'σ (mm)',8);
            view.EtaField = view.numeric(controls,6,3,'η',0.65);
            view.label(controls,7,1,'回路');
            view.TopologyField = uidropdown(controls, ...
                'Items',{'直列','並列'}, ...
                'ItemsData',{'series','parallel'}, ...
                'ValueChangedFcn',@(~,~)app.guarded(@()view.numericChanged()));
            view.TopologyField.Layout.Row = 7;
            view.TopologyField.Layout.Column = 2;
            view.label(controls,7,3,'R(T)');
            view.RTModeField = uidropdown(controls, ...
                'Items',{'線形','多項式','実測表'}, ...
                'ItemsData',{'linear','poly','table'}, ...
                'ValueChangedFcn',@(~,~)app.guarded(@()view.numericChanged()));
            view.RTModeField.Layout.Row = 7;
            view.RTModeField.Layout.Column = 4;
            view.button(controls,8,[1,2],'ロガー CSV を読込',@()view.importLogger());
            view.button(controls,8,[3,4],'R(T) CSV を読込',@()view.importResistanceTable());
            view.button(controls,9,[1,2],'R(T) 多項式を編集', ...
                @()view.editPolynomial());
            view.button(controls,9,[3,4],'配線分岐を編集', ...
                @()view.editBranchMapping());
            view.button(controls,10,[1,4],'多角形 ROI を画像上に描く', ...
                @()view.drawPolygonROI());
            heading = uilabel(controls,'Text', ...
                '銅板 ROI 指標 | P_ROI / P_diffused / Q_Cu', ...
                'FontWeight','bold');
            heading.Layout.Row = 11;
            heading.Layout.Column = [1,4];
            view.MetricsTable = uitable(controls,'ColumnName',{'指標','値'}, ...
                'ColumnEditable',[false,false]);
            view.MetricsTable.Layout.Row = 12;
            view.MetricsTable.Layout.Column = [1,4];
            bottom = uigridlayout(outer,[1,2]);
            bottom.Layout.Row = 2;
            bottom.ColumnWidth = {'1x','1x'};
            view.TempAxes = uiaxes(bottom);
            view.TempAxes.Layout.Column = 1;
            title(view.TempAxes,'電圧別 P_ROI(T)');
            xlabel(view.TempAxes,'発熱線温度 (°C)');
            ylabel(view.TempAxes,'P_ROI (W)');
            view.TimeAxes = uiaxes(bottom);
            view.TimeAxes.Layout.Column = 2;
            title(view.TimeAxes,'実測 P_ROI(t) と E_ROI(t)');
            xlabel(view.TimeAxes,'時間 (s)');
        end
        function refresh(view)
            item = view.App.currentItem();
            if ~isempty(view.ROIHandle) && isvalid(view.ROIHandle)
                delete(view.ROIHandle);
            end
            view.ROIHandle = [];
            cla(view.ImageAxes);
            cla(view.TempAxes);
            cla(view.TimeAxes);
            view.MetricsTable.Data = cell(0,2);
            if isempty(item) || isempty(item.rectifiedImage)
                title(view.ImageAxes, ...
                    '写真を透視補正するか、デモを読み込んでください');
                return;
            end
            roi = view.App.Project.roi;
            view.IsSyncing = true;
            view.XField.Value = roi.centerMM(1);
            view.YField.Value = roi.centerMM(2);
            view.WField.Value = roi.sizeMM(1);
            view.HField.Value = roi.sizeMM(2);
            view.AngleField.Value = roi.angleDeg;
            view.ShapeField.Value = char(roi.shape);
            view.VoltageField.Value = item.circuit.V_rated_V;
            view.PowerField.Value = item.circuit.P20_W;
            view.AlphaField.Value = item.circuit.alpha_per_C;
            view.DutyField.Value = item.circuit.dutyCycle;
            view.SigmaField.Value = item.thermal.sigma_mm;
            view.EtaField.Value = item.thermal.eta_transfer;
            view.TopologyField.Value = char(item.circuit.topology);
            view.RTModeField.Value = char(item.circuit.rtMode);
            view.IsSyncing = false;
            hasGraph = ~isempty(item.wireGraph.edges);
            if hasGraph
                metric = physics.evaluateROIMetrics(item,roi, ...
                    item.circuit.T_ref_C,item.circuit.V_rated_V);
            else
                metric = [];
            end
            view.drawImage(item,metric);
            if view.App.LayerROI.Value
                view.createROI(item,roi);
            end
            if hasGraph
                view.updateMetrics(item,metric);
            end
        end
        function numericChanged(view)
            if view.IsSyncing, return; end
            item = view.App.currentItem();
            if isempty(item), return; end
            roi = view.App.Project.roi;
            previousCenter = roi.centerMM;
            previousSize = roi.sizeMM;
            previousShape = string(roi.shape);
            newCenter = [view.XField.Value,view.YField.Value];
            newSize = [view.WField.Value,view.HField.Value];
            roi.centerMM = newCenter;
            roi.sizeMM = newSize;
            roi.angleDeg = view.AngleField.Value;
            roi.shape = string(view.ShapeField.Value);
            if roi.shape == "circle"
                roi.sizeMM(2) = roi.sizeMM(1);
            elseif roi.shape == "poly"
                if previousShape == "poly" && ~isempty(roi.polyVerticesMM)
                    ratio = newSize./previousSize;
                    roi.polyVerticesMM = newCenter + ...
                        (roi.polyVerticesMM-previousCenter).*ratio;
                else
                    half = roi.sizeMM/2;
                    roi.polyVerticesMM = roi.centerMM + ...
                        [-half(1),-half(2);half(1),-half(2); ...
                        half(1),half(2);-half(1),half(2)];
                end
            end
            roi.validate();
            view.App.Project.roi = roi;
            item.circuit.V_rated_V = view.VoltageField.Value;
            item.circuit.P20_W = view.PowerField.Value;
            item.circuit.alpha_per_C = view.AlphaField.Value;
            item.circuit.dutyCycle = view.DutyField.Value;
            item.circuit.topology = string(view.TopologyField.Value);
            item.circuit.rtMode = string(view.RTModeField.Value);
            item.circuit.validate();
            item.thermal.sigma_mm = view.SigmaField.Value;
            item.thermal.eta_transfer = view.EtaField.Value;
            item.thermal.validate();
            view.App.refreshAll();
        end
        function roiMoved(view, refreshMetrics)
            if nargin < 2, refreshMetrics = true; end
            if view.IsSyncing || isempty(view.ROIHandle) || ~isvalid(view.ROIHandle)
                return;
            end
            item = view.App.currentItem();
            roi = view.App.Project.roi;
            if string(roi.shape) == "circle"
                centerPx = view.ROIHandle.Center;
                diameter = 2*view.ROIHandle.Radius/item.calibration.pxPerMm;
                roi.sizeMM = [diameter,diameter];
            elseif string(roi.shape) == "poly"
                roi.polyVerticesMM = vision.pxToPhysicalMM( ...
                    view.ROIHandle.Position,item.calibration);
                centerPx = mean(view.ROIHandle.Position,1);
                roi.angleDeg = 0;
            else
                position = view.ROIHandle.Position;
                centerPx = position(1:2)+position(3:4)/2;
                roi.sizeMM = position(3:4)/item.calibration.pxPerMm;
                if isprop(view.ROIHandle,'RotationAngle')
                    roi.angleDeg = -view.ROIHandle.RotationAngle - ...
                        item.calibration.xAxisAngleDeg;
                end
            end
            roi.centerMM = vision.pxToPhysicalMM(centerPx,item.calibration);
            roi.validate();
            view.App.Project.roi = roi;
            view.IsSyncing = true;
            view.XField.Value = roi.centerMM(1);
            view.YField.Value = roi.centerMM(2);
            view.WField.Value = roi.sizeMM(1);
            view.HField.Value = roi.sizeMM(2);
            view.AngleField.Value = roi.angleDeg;
            view.IsSyncing = false;
            if refreshMetrics && ~isempty(item.wireGraph.edges)
                view.updateMetrics(item,physics.evaluateROIMetrics(item,roi, ...
                    item.circuit.T_ref_C,item.circuit.V_rated_V));
            end
            if refreshMetrics
                view.App.CompareTab.refresh();
            end
        end
        function importLogger(view)
            item = view.App.currentItem();
            if isempty(item), return; end
            [name,folder] = uigetfile('*.csv','ロガー CSV を読み込む');
            if isequal(name,0), return; end
            imported = view.App.runBusy('ロガー CSV を読み込んでいます', ...
                @()io.importLoggerCSV(fullfile(folder,name)));
            imported.sigma_mm = item.thermal.sigma_mm;
            imported.eta_transfer = item.thermal.eta_transfer;
            item.thermal = imported;
            view.App.refreshAll();
        end
        function drawPolygonROI(view)
            item = view.App.currentItem();
            if isempty(item) || isempty(item.rectifiedImage)
                error('HTRBench:MissingImage', ...
                    '先に HTR 写真を校正してください。');
            end
            if ~isempty(view.ROIHandle) && isvalid(view.ROIHandle)
                delete(view.ROIHandle);
            end
            view.ROIHandle = [];
            marker = drawpolygon(view.ImageAxes,'Color',[1,0.55,0]);
            if size(marker.Position,1) < 3
                delete(marker);
                view.App.refreshAll();
                return;
            end
            pointsMM = vision.pxToPhysicalMM(marker.Position,item.calibration);
            delete(marker);
            roi = view.App.Project.roi;
            roi.shape = "poly";
            roi.polyVerticesMM = pointsMM;
            roi.centerMM = mean(pointsMM,1);
            roi.sizeMM = max(pointsMM,[],1)-min(pointsMM,[],1);
            roi.angleDeg = 0;
            roi.validate();
            view.App.Project.roi = roi;
            view.App.refreshAll();
        end
        function importResistanceTable(view)
            item = view.App.currentItem();
            if isempty(item), return; end
            [name,folder] = uigetfile('*.csv','R(T) CSV を読み込む (T_C, R_ohm)');
            if isequal(name,0), return; end
            data = readtable(fullfile(folder,name));
            if width(data) < 2
                error('HTRBench:InvalidCircuit', ...
                    'R(T) CSV には温度列と抵抗列が必要です。');
            end
            item.circuit.tableT_C = data{:,1};
            item.circuit.tableR_ohm = data{:,2};
            item.circuit.rtMode = "table";
            item.circuit.validate();
            view.App.refreshAll();
        end
        function editPolynomial(view)
            item = view.App.currentItem();
            if isempty(item), return; end
            initial = strjoin(compose('%.6g',item.circuit.polyCoeffs),', ');
            [answer,accepted] = ui.promptText(view.App.Figure, ...
                'R(T) 多項式','係数 a1, a2, ... を入力してください:',initial);
            if ~accepted, return; end
            cleaned = regexprep(char(answer),'[\[\],;]',' ');
            coefficients = sscanf(cleaned,'%f')';
            if isempty(coefficients) || any(~isfinite(coefficients))
                error('HTRBench:InvalidCircuit', ...
                    '有限の多項式係数を入力してください。');
            end
            item.circuit.polyCoeffs = coefficients;
            item.circuit.rtMode = "poly";
            item.circuit.validate();
            view.App.refreshAll();
        end
        function editBranchMapping(view)
            item = view.App.currentItem();
            if isempty(item) || isempty(item.wireGraph.edges), return; end
            [newGraph,newBranchR,accepted] = ui.editBranches(view.App.Figure, ...
                item.wireGraph,item.circuit.branchR20_ohm);
            if ~accepted, return; end
            item.wireGraph = newGraph;
            item.circuit.branchR20_ohm = newBranchR;
            item.circuit.validate();
            view.App.refreshAll();
        end
    end
    methods (Access = private)
        function control = numeric(view,layout,row,column,label,value)
            view.label(layout,row,column,label);
            control = uieditfield(layout,'numeric','Value',value, ...
                'ValueChangedFcn',@(~,~)view.App.guarded(@()view.numericChanged()));
            control.Layout.Row = row;
            control.Layout.Column = column+1;
        end
        function label(~,layout,row,column,textValue)
            control = uilabel(layout,'Text',textValue);
            control.Layout.Row = row;
            control.Layout.Column = column;
        end
        function button(view,layout,row,columns,textValue,callback)
            control = uibutton(layout,'Text',textValue, ...
                'ButtonPushedFcn',@(~,~)view.App.guarded(callback));
            control.Layout.Row = row;
            control.Layout.Column = columns;
        end
        function drawImage(view,item,metric)
            displayImage = im2double(item.rectifiedImage);
            if size(displayImage,3) == 1
                displayImage = repmat(displayImage,1,1,3);
            end
            if ~view.App.LayerImage.Value
                displayImage(:) = 0.15;
            end
            if view.App.LayerHeat.Value && ~isempty(metric)
                [u,v] = meshgrid(1:size(displayImage,2),1:size(displayImage,1));
                physical = vision.pxToPhysicalMM([u(:),v(:)],item.calibration);
                map = metric.heatMap;
                heat = interp2(map.xMM,map.yMM,map.surfaceHeatFlux_W_m2, ...
                    physical(:,1),physical(:,2),'linear',0);
                heat = reshape(heat,size(u));
                heat = heat/max(max(heat(:)),eps);
                palette = hot(256);
                colored = ind2rgb(max(1,min(256,round(255*heat)+1)),palette);
                displayImage = 0.6*displayImage+0.4*colored;
            end
            image(view.ImageAxes,displayImage);
            axis(view.ImageAxes,'image');
            view.ImageAxes.YDir = 'reverse';
            title(view.ImageAxes,'ROI をドラッグ・回転すると数値が更新されます');
            hold(view.ImageAxes,'on');
            if view.App.LayerWire.Value
                for k = 1:numel(item.wireGraph.edges)
                    if ~item.wireGraph.edges(k).isHeating && ...
                            ~view.App.LayerCold.Value, continue; end
                    pointsPx = vision.physicalMMToPx(item.wireGraph.edges(k).ptsMM, ...
                        item.calibration);
                    if item.wireGraph.edges(k).isHeating
                        edgeColor = [0,0.72,0.2];
                    else
                        edgeColor = [0.5,0.5,0.5];
                    end
                    plot(view.ImageAxes,pointsPx(:,1),pointsPx(:,2), ...
                        'Color',edgeColor,'LineWidth',1);
                end
            end
            if view.App.LayerEndpoints.Value
                ui.drawWireNodes(view.ImageAxes,item.wireGraph,item.calibration);
            end
            if view.App.LayerDatum.Value
                ui.drawDatumAxes(view.ImageAxes,item.calibration);
            end
            hold(view.ImageAxes,'off');
        end
        function createROI(view,item,roi)
            centerPx = vision.physicalMMToPx(roi.centerMM,item.calibration);
            switch string(roi.shape)
                case "rect"
                    pixelSize = roi.sizeMM*item.calibration.pxPerMm;
                    view.ROIHandle = drawrectangle(view.ImageAxes, ...
                        'Position',[centerPx-pixelSize/2,pixelSize], ...
                        'Color',[1,0.55,0]);
                    if isprop(view.ROIHandle,'RotationAngle')
                        view.ROIHandle.RotationAngle = -roi.angleDeg- ...
                            item.calibration.xAxisAngleDeg;
                    end
                    if isprop(view.ROIHandle,'Rotatable')
                        view.ROIHandle.Rotatable = true;
                    end
                case "circle"
                    view.ROIHandle = drawcircle(view.ImageAxes,'Center',centerPx, ...
                        'Radius',roi.sizeMM(1)*item.calibration.pxPerMm/2, ...
                        'Color',[1,0.55,0]);
                case "poly"
                    positions = vision.physicalMMToPx(roi.polyVerticesMM, ...
                        item.calibration);
                    view.ROIHandle = drawpolygon(view.ImageAxes, ...
                        'Position',positions,'Color',[1,0.55,0]);
            end
            addlistener(view.ROIHandle,'ROIMoved', ...
                @(~,~)view.App.guarded(@()view.roiMoved()));
            addlistener(view.ROIHandle,'MovingROI', ...
                @(~,~)view.App.guarded(@()view.roiMoved(false)));
        end
        function updateMetrics(view,item,metric)
            labels = {'ROI内線長 (mm)';'ROI抵抗 (Ω)';'P_ROI (W)'; ...
                'P_diffused (W)';'Q_Cu (W)';'局所出力比 (%)'; ...
                '面積当たり出力 (W/cm²)';'面積当たり出力 (W/m²)'; ...
                '最近線距離 (mm)';'内部 CV'; ...
                '左右差 (%)';'上下差 (%)'};
            values = [metric.L_ROI_mm;metric.R_ROI_ohm;metric.P_ROI_W; ...
                metric.P_diffused_W;metric.Q_Cu_W;metric.eta_ROI_pct; ...
                metric.powerDensity_W_cm2;metric.powerDensity_W_m2; ...
                metric.d_min_mm;metric.CV_internal; ...
                metric.LR_diff_pct;metric.TB_diff_pct];
            view.MetricsTable.Data = [labels,cellstr(compose('%.5g',values))];
            curve = physics.computePowerVsTemp(item.wireGraph,item.circuit, ...
                (20:5:100)',item.circuit.V_eval_list_V);
            lengths = [item.wireGraph.edges.lengthMM]';
            ratio = zeros(size(lengths));
            valid = lengths > 0;
            ratio(valid) = metric.edgeLengthROI_mm(valid)./lengths(valid);
            roiPower = squeeze(sum(curve.edgePowerW.*reshape(ratio,[],1,1),1));
            cla(view.TempAxes);
            plot(view.TempAxes,curve.T_C,roiPower,'LineWidth',1.5);
            xlabel(view.TempAxes,'発熱線温度 (°C)');
            ylabel(view.TempAxes,'P_ROI (W)');
            title(view.TempAxes,'ROI 内の発生電熱');
            voltageLabels = compose('%.1f V',curve.V_V);
            legend(view.TempAxes,voltageLabels,'Location','best');
            cla(view.TimeAxes);
            if ~isempty(item.thermal.t_s) && ~isempty(item.thermal.V_V)
                series = physics.computePowerVsTime(item.wireGraph,item.circuit, ...
                    item.thermal,view.App.Project.roi,item.calibration);
                yyaxis(view.TimeAxes,'left');
                plot(view.TimeAxes,series.t_s,series.P_ROI_W,'LineWidth',1.5);
                ylabel(view.TimeAxes,'P_ROI (W)');
                yyaxis(view.TimeAxes,'right');
                plot(view.TimeAxes,series.t_s,series.E_ROI_J,'LineWidth',1.5);
                ylabel(view.TimeAxes,'E_ROI (J)');
                xlabel(view.TimeAxes,'時間 (s)');
                title(view.TimeAxes,'実測の局所出力と累積エネルギー');
            else
                title(view.TimeAxes,'P(t) / E(t) にはロガー CSV を読み込んでください');
            end
        end
    end
end
