function export_python(source, folder)
%EXPORT_PYTHON Export a trusted HTRBench MAT project without altering it.
if isfile(folder) || isfolder(folder)
    error('HTRBench:ExistingFolder','Choose a new exchange directory.');
end
p = io.loadProject(source);
p.validate();
mkdir(folder);
items = cell(1,numel(p.items));
for k = 1:numel(p.items)
    it = p.items(k);
    if it.wireGraphDirty
        error('HTRBench:StaleTopology','Rebuild topology before migration.');
    end
    rec = struct('id',it.id,'name',it.name,'selected',it.selectedForCompare, ...
        'color',it.colorRGB,'calibration',fieldsOf(it.calibration,{'tform'}), ...
        'circuit',fieldsOf(it.circuit,{}),'thermal',fieldsOf(it.thermal,{}), ...
        'graph',fieldsOf(it.wireGraph,{}));
    if ~isempty(it.calibration.tform)
        tf = it.calibration.tform;
        if isprop(tf,'A')
            rec.calibration.matrix = tf.A;
        else
            rec.calibration.matrix = tf.T';
        end
    end
    for field = ["rawImage","rectifiedImage","wireMask","nonHeatingMask", ...
            "rawCarrierMask","carrierMask","padMask"]
        data = it.(field);
        if ~isempty(data)
            file = sprintf('%04d_%s.png',k,field);
            imwrite(data,fullfile(folder,file));
            rec.(field) = file;
        end
    end
    items{k} = rec;
end
result = struct('format','HTRExchange/1','name',p.name,'items',{items}, ...
    'roi',fieldsOf(p.roi,{}),'reference',p.referencePowerW,'mode',p.normalizationMode);
fid = fopen(fullfile(folder,'exchange.json'),'wt','n','UTF-8');
if fid < 0, error('HTRBench:SaveError','Cannot write exchange file.'); end
guard = onCleanup(@()fclose(fid));
fprintf(fid,'%s',jsonencode(result));
end

function result = fieldsOf(value,ignored)
result = struct();
names = setdiff(properties(value),ignored);
for n = 1:numel(names)
    result.(names{n}) = value.(names{n});
end
end
