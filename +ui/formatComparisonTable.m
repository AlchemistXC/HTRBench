function [displayData,labels] = formatComparisonTable(summary,baselineIndex)
%FORMATCOMPARISONTABLE Present compact values without changing export data.
if nargin < 2 || isempty(baselineIndex), baselineIndex = 1; end
rowCount = height(summary);
if rowCount == 0
    displayData = cell(0,0);
    labels = {};
    return;
end
validateattributes(baselineIndex,{'numeric'}, ...
    {'scalar','integer','>=',1,'<=',rowCount});
names = string(summary.Properties.VariableNames);
keep = true(size(names));
for column = 1:numel(names)
    values = summary.(char(names(column)));
    if isnumeric(values) && all(~isfinite(values(:)))
        keep(column) = false;
    end
end
names = names(keep);
priority = ["HTR","P_ROI_W","P_diffused_W","Q_Cu_W","L_ROI_mm"];
ordered = strings(1,0);
for k = 1:numel(priority)
    if any(names == priority(k))
        ordered(end+1) = priority(k); %#ok<AGROW>
    end
end
names = [ordered,names(~ismember(names,ordered))];
labels = ui.comparisonColumnNames(names);
displayData = cell(rowCount,numel(names)+1);
for column = 1:numel(names)
    values = summary.(char(names(column)));
    if ~isnumeric(values)
        displayData(:,column) = cellstr(string(values));
        continue;
    end
    format = '%.3f';
    if names(column) == "wireEntryCount"
        format = '%.0f';
    elseif names(column) == "L_ROI_mm" || names(column) == "d_min_mm" || ...
            contains(names(column),"_L_mm") || ...
            names(column) == "E_ROI_J" || names(column) == "E_HTR_J"
        format = '%.1f';
    elseif contains(names(column),"_W") || ...
            contains(names(column),"_W_cm2") || ...
            contains(names(column),"_W_m2") || ...
            names(column) == "R_ROI_ohm"
        format = '%.2f';
    elseif contains(names(column),"_pct")
        format = '%.1f';
    end
    for row = 1:rowCount
        if isfinite(values(row))
            displayData{row,column} = sprintf(format,values(row));
        else
            displayData{row,column} = '—';
        end
    end
end
referenceW = summary.P_ROI_W(baselineIndex);
for row = 1:rowCount
    if isfinite(referenceW) && abs(referenceW) > eps && ...
            isfinite(summary.P_ROI_W(row))
        differencePct = 100*(summary.P_ROI_W(row)/referenceW-1);
        displayData{row,end} = sprintf('%+.1f%%',differencePct);
    else
        displayData{row,end} = '—';
    end
end
labels{end+1} = '基準比 P_ROI (%)';
powerColumn = find(names == "P_ROI_W",1);
if ~isempty(powerColumn)
    order = [1:powerColumn,numel(labels),powerColumn+1:numel(names)];
    labels = labels(order);
    displayData = displayData(:,order);
end
end
