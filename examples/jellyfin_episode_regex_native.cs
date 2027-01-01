using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Text.RegularExpressions;
using System.Text.Json;
using System.Security.Cryptography;
using System.Text;
var bytes=File.ReadAllBytes(args[0]);
var header=Encoding.ASCII.GetBytes($"blob {bytes.Length}\0");
if(Convert.ToHexString(SHA1.HashData(header.Concat(bytes).ToArray())).ToLowerInvariant()!="097f52aae3c4c89d9fe2fe27ca762ddd2da70384") throw new Exception("source pin");
var lines=File.ReadAllLines(args[0]);
var regexes=new[]{355,387,398}.Select(i=>{
  var m=Regex.Match(lines[i-1],"new EpisodeExpression\\(@\"(.*)\"\\)");
  if(!m.Success)throw new Exception($"source expression {i}");
  return new Regex(m.Groups[1].Value,RegexOptions.IgnoreCase|RegexOptions.Compiled);
}).ToArray();
var results=new List<object>();
foreach(var s in new[]{1,5,11})foreach(var e in new[]{1,2,15})foreach(var kind in new[]{"comma","space","canonical"}){
 var basename=kind switch{"comma"=>$"Season {s:00}, Episode {e:00} Title.mkv","space"=>$"Season {s:00} Episode {e:00} Title.mkv",_=>$"S{s:00}E{e:00} Title.mkv"};
 var path=$"/Demo/Season {s:00}/{basename}";
 var matches=regexes.Select(r=>r.Match(path)).ToArray();
 var idx=Array.FindIndex(matches,m=>m.Success);
 if(idx<0)throw new Exception("unexpected no match");
 var selected=matches[idx];
 results.Add(new {kind,season=s,episode=e,expression=idx+1,parsed=selected.Groups["epnumber"].Value});
}
Console.WriteLine(JsonSerializer.Serialize(results,new JsonSerializerOptions{WriteIndented=true}));
